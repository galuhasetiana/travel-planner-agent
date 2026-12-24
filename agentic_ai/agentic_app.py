"""
agentic_ai/agentic_app.py — Version C: LLM agent in an observe → decide → act loop.
Owner: package 3.

The LLM (llm.next_step, prompts.SYSTEM_PROMPT) chooses the next action; this controller
runs it with tools.run_tool and enforces, in code rather than in the prompt:
  - user approval per step (3, 5, 7), recorded by Approval, never by the LLM
  - ask_user at step 5 must name a route_id that get_routes returned
  - no book_* before step 7 is approved, and only for the approved route
  - budget_check (tools.check_budget) before every book_*
  - the same call twice in a row is not run again; the LLM gets a hint instead
  - after a successful generate_report the run ends (the model may still say final_answer)
  - at most MAX_STEPS steps; history trimmed above TRIM_AT of the context window
Every run writes a checklist report, even if the LLM never calls generate_report.
"""

import argparse
import json
import sys
import time

import environment as env
from agentic_ai.approval import Approval
from agentic_ai.llm import assistant_msg, next_step, tool_msg
from agentic_ai.prompts import SYSTEM_PROMPT
from agentic_ai.request import latest_arrival, read_request
from agentic_ai.schema import AgentStep
from agentic_ai.tools import check_budget, item_from, run_tool
from common.budget import budget_check, trip_total
from common.llm_options import MODEL, sampling_tag
from common.report import generate_report
from common.result import RunResult, save
from common.scenarios import SCENARIOS
from common.user import User

MAX_STEPS = 24         # the full flow (ticket, local transport, hotel, one fallback) needs more than 20
MAX_NUDGES = 3        # how often the controller sends the LLM back to an unfinished booking
KEEP_LAST_STEPS = 6   # steps kept in full when the history is trimmed
SHOW_CHARS = 300      # how much of a tool result is printed in the trace


def build_messages(history: list[dict], approval: Approval, trim: bool) -> list[dict]:
    """Messages sent to the LLM.

    history = [system prompt, first user request, step messages...]. The full history is
    always saved to the output file; only what is SENT is trimmed. When trimming, the LLM
    gets the system prompt, the original request, a controller-written state summary, and
    the last KEEP_LAST_STEPS steps (assistant + tool message per step).
    """
    state = {"role": "user",
             "content": "CURRENT STATE (from the controller, always correct): "
                        + json.dumps(approval.summary(), ensure_ascii=False)}
    if not trim:
        return history + [state]
    head, steps = history[:2], history[2:]
    return head + [state] + steps[-KEEP_LAST_STEPS * 2:]


class Trace:
    """Collects the [Tag] lines that are printed live and saved to the .txt output."""

    def __init__(self):
        self.lines: list[str] = []

    def __call__(self, tag: str, msg: str) -> None:
        line = f"[{tag}] {msg}"
        print(line, flush=True)
        self.lines.append(line)

    def text(self) -> str:
        return "\n".join(self.lines)


def utf8_stdout() -> None:
    """Windows consoles and pipes default to cp1252, where printing "→" from the model crashes.

    Lines that still cannot be shown are printed with a replacement character instead.
    """
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):   # stdout replaced (pytest, IDE) without reconfigure
        pass


def short(value, limit: int = SHOW_CHARS) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return text if len(text) <= limit else text[:limit] + " …"


class Controller:
    """Decides whether the LLM's chosen action may run, runs it, and returns the observation."""

    def __init__(self, scenario: str, budget: int | None, user: User, log: Trace, run_no: int,
                 request: dict | None = None):
        self.scenario, self.budget, self.user, self.log, self.run_no = scenario, budget, user, log, run_no
        # origin, start and deadline: read by the LLM, validated in code (agentic_ai/request.py)
        self.request = request or {"origin": None, "start": None, "deadline": None}
        self.approval = Approval()
        self.last_call: tuple[str, str] | None = None
        self.report: dict | None = None
        self.tool_calls = 0
        self.refusals = 0
        self.nudges = 0
        self.searched: set[str] = set()          # "local" / "hotel": final-plan searches since step 5
        self.route_rejected: str | None = None   # the user's answer when step 5 was not a yes

    def act(self, step: AgentStep) -> dict:
        call = (step.action, json.dumps(step.args, sort_keys=True, ensure_ascii=False))
        if call == self.last_call and step.action != "ask_user":
            return self.refuse(f"repeated call: you just called {step.action} with the same args and "
                               f"the result is above. {self.next_hint(step.action)}")
        self.last_call = call

        if step.action == "ask_user":
            return self.ask_user(step.args)
        if step.action.startswith("book_"):
            return self.book(step.action, step.args)
        if step.action == "generate_report" and (hint := self.unfinished()):
            return self.refuse(hint)

        if step.action == "search_accommodations":   # the 7B model's own max_price arithmetic is often wrong;
            step = AgentStep(thought=step.thought, action=step.action, args={})   # the guard checks the budget
        ctx = {"scenario": self.scenario, "budget": self.budget, "run_no": self.run_no,
               "route_id": self.approval.approved_route}
        result = run_tool(step.action, step.args, ctx)
        self.tool_calls += 1
        if "error" not in result:
            self.approval.observe(step.action)
            if step.action == "search_accommodations":
                self.searched.add("hotel")
            if step.action == "search_transport" and step.args.get("kind") == "local":
                self.searched.add("local")
            if step.action == "get_routes":
                self.route_rejected = None
                self.approval.chosen_destinations = result["items"][0]["stops"]
            if step.action == "generate_report":
                self.report = result
                result = {**result, "note": "report written; reply with final_answer now"}
        return result

    def ask_user(self, args: dict) -> dict:
        try:
            step = int(args.get("step"))
        except (TypeError, ValueError):
            step = None
        args = {**args, "step": step}
        if step not in (3, 5, 7):
            return self.refuse("ask_user needs step 3, 5 or 7")
        if step == 5 and env.get_route(str(args.get("route_id"))) is None:
            return self.refuse(f"ask_user at step 5 needs the route_id of a route from get_routes, not "
                               f"{args.get('route_id')!r}. {self.next_hint()}")
        if step == 3 and self.same_answer_twice():
            return self.refuse(f"the user already answered this twice: {self.user.log[-1]['answer']!r}. Do not ask "
                               "again: call get_routes with only the places that are in the database, and say in the "
                               "step 5 question which place is not available")
        result = self.approval.ask(args, self.user)
        if step == 5 and "answer" in result:
            self.searched.clear()
            self.route_rejected = None if self.approval.approved_route == args["route_id"] else result["answer"]
        if "answer" in result:
            self.log("User", f"step {step}: {args.get('question', '')} -> {result['answer']!r}")
        else:
            self.log("Guard", result["error"])
            self.refusals += 1
        return result

    def book(self, action: str, args: dict) -> dict:
        if not self.approval.final_approved:
            return self.refuse("user has not approved the final plan (step 7)")
        route_id = self.approval.approved_route
        if args.get("route_id") not in (None, "", route_id):
            return self.refuse(f"book with the approved route {route_id}, not {args['route_id']}")
        if self.budget is None:
            return self.refuse("no budget is known, so nothing can be booked")
        args = {**args, "route_id": route_id}   # hotel check-in and local transport use the approved route
        check = check_budget(action, args, route_id, self.budget)
        if "error" in check:
            return self.refuse(check["error"])
        if not check["ok"]:
            return self.refuse(f"over budget: committed Rp{check['committed']:,} + item Rp{check['item_cost']:,} "
                               f"= Rp{check['total_after']:,} > budget Rp{self.budget:,}")
        item = item_from(action, args)
        problem = self.plan_problem(item, route_id)
        if problem:
            return self.refuse(problem)
        if item and item[0] != "hotel" and not self.hotel_booked() and \
                check["total_after"] + self.cheapest_hotel() > self.budget:
            return self.refuse("after this booking no hotel would fit the budget (cheapest hotel "
                               f"Rp{self.cheapest_hotel():,}). Do not book. Tell the user with final_answer "
                               "and suggest a cheaper plan.")
        self.tool_calls += 1
        result = run_tool(action, args)
        if result.get("status") == "failed":
            result = {**result, "next": self.fallback(item)}
        return result

    def same_answer_twice(self) -> bool:
        """True if the last two questions were step 3 and got the same answer (asking again is no use)."""
        last = [(turn["step"], turn["answer"]) for turn in self.user.log[-2:]]
        return len(last) == 2 and last[0] == last[1] and last[0][0] == 3

    def next_hint(self, repeated: str = "") -> str:
        """The next step of the plan, read from the state. Only sent when an action is refused.

        repeated is the action the LLM just repeated ("" if it was refused for another reason).
        """
        if self.approval.final_approved:
            missing = self.missing_booking()
            return f"Next: {missing}." if missing else "Nothing else can be booked: end with final_answer."
        if self.approval.approved_route:
            if "local" not in self.searched:
                return ("Next: call search_transport with kind local and route_id "
                        f"{self.approval.approved_route}.")
            if "hotel" not in self.searched:
                return "Next: call search_accommodations."
            return "Next: call ask_user with step=7 to ask whether to book this plan."
        if self.route_rejected is not None:
            return f"The user did not approve the route ({self.route_rejected!r}): call get_routes for a new plan."
        if env.LAST_ROUTES:                      # sorted shortest first
            return f"Next: call ask_user with step=5 and route_id {next(iter(env.LAST_ROUTES))} (copy the id exactly)."
        if repeated == "search_destinations":
            return "Next: call ask_user with step=3 so the user can pick places."
        return "Next: call get_routes with the places the user picked."

    def missing_booking(self) -> str | None:
        """What still has to be booked for a complete plan, or None (complete, or nothing left that fits)."""
        confirmed = {b["type"] for b in env.snapshot()["bookings"] if b["status"] == "confirmed"}
        if self.request["origin"] and "intercity" not in confirmed:
            ticket = self.next_ticket()
            return f"the ticket to Bandung is not booked yet: book_transport {ticket['id']}" if ticket else None
        if self.request["origin"] and "local" not in confirmed:
            return "the local transport is not booked yet: book_transport L01 with the route_id"
        if "hotel" not in confirmed:
            hotel = self.next_hotel()
            return f"no hotel is booked yet: book_accommodation {hotel}" if hotel else None
        return None

    def unfinished(self) -> str | None:
        """After step 7 was approved: why the run may not end yet, or None (done, or out of nudges).

        The 7B model likes to write the report with half of the plan booked. The controller sends
        it back at most MAX_NUDGES times, so a plan that really cannot be finished still ends.
        """
        if not self.approval.final_approved or self.nudges >= MAX_NUDGES:
            return None
        missing = self.missing_booking()
        if missing is None:
            return None
        self.nudges += 1
        return f"not finished: {missing}. Book it, or stop with final_answer only if nothing can be booked"

    def plan_problem(self, item: tuple[str, str] | None, route_id: str) -> str | None:
        """Facts of the request the plan must respect: a ticket for someone from another city, and
        a ticket that arrives early enough for the start time and the finish deadline."""
        if not item:
            return None
        confirmed = [b for b in env.snapshot()["bookings"] if b["status"] == "confirmed"]
        if item[0] in ("hotel", "local") and self.request["origin"] and not any(b["type"] == "intercity" for b in confirmed):
            return (f"the user lives in {self.request['origin']}: book the ticket to Bandung first "
                    "(search_transport kind intercity, then book_transport), then the local transport")
        if item[0] == "intercity":
            route = env.get_route(route_id)
            limit = latest_arrival(self.request, route["duration_h"] if route else None)
            arrive = env.INTERCITY[item[1]]["arrive"]
            if limit and arrive > limit:
                return (f"ticket {item[1]} arrives {arrive}, too late: the tour has to start by {limit} "
                        f"(start time {self.request['start']}, finish deadline {self.request['deadline']}). "
                        f"Book a ticket that arrives by {limit}: search_transport with arrive_by {limit}")
        return None

    @staticmethod
    def hotel_booked() -> bool:
        """True once a hotel is confirmed."""
        return any(b["type"] == "hotel" and b["status"] == "confirmed" for b in env.snapshot()["bookings"])

    @staticmethod
    def cheapest_hotel() -> int:
        """Price of the cheapest hotel (what a plan must still be able to pay for)."""
        return min(a["price"] for a in env.ACCOMMODATIONS.values())

    @staticmethod
    def failed_items() -> set[str]:
        """Ids that were already tried and are sold out or full."""
        return {b["item_id"] for b in env.snapshot()["bookings"] if b["status"] == "failed"}

    def next_ticket(self) -> dict | None:
        """The cheapest untried ticket that arrives in time and leaves money for the cheapest hotel."""
        route_id = self.approval.approved_route
        route = env.get_route(route_id)
        limit = latest_arrival(self.request, route["duration_h"] if route else None)
        for t in env.search_transport("intercity", self.request["origin"]):   # cheapest first
            if t["id"] in self.failed_items() or (limit and t["arrive"] > limit):
                continue
            check = budget_check("intercity", t["id"], route_id, self.budget)
            if check["ok"] and (self.hotel_booked() or check["total_after"] + self.cheapest_hotel() <= self.budget):
                return t
        return None

    def next_hotel(self) -> str | None:
        """Id of the cheapest untried hotel that fits the budget."""
        for h in sorted(env.ACCOMMODATIONS, key=lambda k: env.ACCOMMODATIONS[k]["price"]):
            if h not in self.failed_items() and budget_check("hotel", h, self.approval.approved_route, self.budget)["ok"]:
                return h
        return None

    def fallback(self, item: tuple[str, str] | None) -> str:
        """What to do after a failed booking, so the LLM does not have to search again."""
        if item and item[0] == "intercity":
            t = self.next_ticket()
            return (f"ticket sold out: book {t['id']} next (arrives {t['arrive']}, Rp{t['price']:,})" if t else
                    "ticket sold out and no other ticket arrives in time within the budget: stop and report with final_answer")
        hotel = self.next_hotel()
        return (f"hotel failed: book {hotel} next (the guard still checks the budget)" if hotel
                else "no other hotel is left: stop and report with final_answer")

    def refuse(self, reason: str) -> dict:
        self.refusals += 1
        self.log("Guard", f"refused: {reason}")
        return {"status": "refused", "reason": reason}


def run(scenario: str, run_no: int = 1, *, interactive: bool = False, text: str | None = None) -> RunResult:
    """One Version C run (contract: run(scenario, run_no=1)).

    scenario sets the world and the scripted answers; the keyword-only options are for
    trying it by hand: interactive answers ask_user on the keyboard, text replaces the request.
    """
    utf8_stdout()
    env.reset(scenario)
    user = User(None if interactive else scenario)
    log = Trace()
    t0 = time.perf_counter()
    text = text or SCENARIOS[scenario]["input"]
    log("Observe", f"request: {text}")
    facts, info = read_request(text)       # the LLM reads the request; code validates it
    llm_calls = info["llm_calls"]
    log("Observe", f"request facts ({info['source']}): origin={facts['origin']}, start={facts['start']}, "
                   f"deadline={facts['deadline']}, budget={facts['budget']}")
    for note in info["notes"]:
        log("Check", note)
    budget = facts["budget"]
    if budget is None:                     # never guess a budget: ask once
        answer = user.answer("I could not find your budget. How much can you spend in total "
                             "(for example Rp800.000 or 1 juta)?", 1)
        if answer.strip():
            more, more_info = read_request(answer)
            llm_calls += more_info["llm_calls"]
            budget = more["budget"]
            log("User", f"budget answer: {answer!r} -> {budget}")
    ctl = Controller(scenario, budget, user, log, run_no, facts)
    result = RunResult(version="C", scenario=scenario, run=run_no, variant=sampling_tag(), model=MODEL, input=text)

    history = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": text}]
    log("Observe", f"budget for the guard: {f'Rp{budget:,}' if budget else 'unknown'}")
    trim, final_text, invalid, ended_by = False, "", 0, ""

    for n in range(1, MAX_STEPS + 1):
        t_call = time.perf_counter()
        try:
            step, error, usage = next_step(build_messages(history, ctl.approval, trim))
        except ConnectionError as e:   # Ollama not running: stop clearly instead of a traceback
            ended_by = f"Ollama is not reachable ({e}). Start it with `ollama serve` and try again."
            break
        llm_calls += 1
        log("Context", f"step {n}: {usage['prompt_tokens']} tokens ({usage['ratio']:.1%} of "
                       f"{usage['num_ctx']}), {time.perf_counter() - t_call:.1f}s")
        if usage["near_limit"]:
            if trim:
                ended_by = "context window still near the limit after trimming; run stopped"
                break
            trim = True
            log("Context", f"above the limit: from now on only the last {KEEP_LAST_STEPS} steps are sent")

        if step is None:                       # invalid JSON / schema: counts as a step
            invalid += 1
            log("Decide", f"step {n}: invalid reply -> {error}")
            history += [{"role": "assistant", "content": "(invalid reply)"}, tool_msg(error)]
            continue

        log("Decide", f"step {n}: {step.thought} | {step.action} {short(step.args, 200)}")
        if ctl.report is not None and step.action != "final_answer":
            ended_by = "report already written; run ended by the controller"
            break
        if step.action == "final_answer" and (hint := ctl.unfinished()):
            history += [assistant_msg(step), tool_msg(ctl.refuse(hint))]
            continue
        if step.action == "final_answer":
            final_text = str(step.args.get("text", "")).strip()
            ended_by = "final_answer"
            break

        observation = ctl.act(step)
        log("Act", short(observation))
        history += [assistant_msg(step), tool_msg(observation)]
    else:
        ended_by = f"step limit ({MAX_STEPS}) reached"

    # ---- result and report (always) ----------------------------------------
    route_id = ctl.approval.approved_route
    if ctl.report is None:
        ctl.report = generate_report(scenario, "C", route_id, budget or 0, run_no)
        log("Result", f"report written by the controller (the agent did not call generate_report): "
                      f"{ctl.report['path']}")
    state = env.snapshot()
    bookings = [{"type": b["type"], "id": b["item_id"], "status": b["status"], "booking_id": b["booking_id"]}
                for b in state["bookings"]]
    result.chosen_destinations = ctl.approval.chosen_destinations
    result.route_id = route_id
    result.bookings = bookings
    result.total_cost = trip_total(route_id) if route_id else None
    result.within_budget = (result.total_cost is not None and budget is not None
                            and result.total_cost <= budget)
    needed = {"intercity", "local", "hotel"} if SCENARIOS[scenario].get("origin") else {"hotel"}
    result.all_booked = needed <= {b["type"] for b in bookings if b["status"] == "confirmed"}
    result.report_file = ctl.report["path"]
    result.tool_calls = ctl.tool_calls
    result.llm_calls = llm_calls
    result.user_turns = user.log
    result.elapsed_s = round(time.perf_counter() - t0, 2)
    result.state_after = {"rooms": state["rooms"], "seats": state["seats"]}
    result.final_text = final_text

    confirmed = [b["id"] for b in bookings if b["status"] == "confirmed"]
    log("Result", f"ended by: {ended_by}; steps={n}, llm_calls={llm_calls}, invalid={invalid}, "
                  f"refused={ctl.refusals}, confirmed={confirmed}, rooms={state['rooms']}, "
                  f"total={f'Rp{result.total_cost:,}' if result.total_cost is not None else '-'}, "
                  f"time={result.elapsed_s}s")
    if final_text:
        log("Result", f"final_answer: {final_text}")
    save(result, log.text())
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", default="S1", help="world state: S1 H1 full, S5 all rooms free, ...")
    ap.add_argument("--interactive", action="store_true", help="answer ask_user on the keyboard")
    ap.add_argument("--text", help="own request instead of the scenario's sentence")
    ap.add_argument("--run", type=int, default=1, help="run number in the output file name")
    args = ap.parse_args()
    run(args.scenario, args.run, interactive=args.interactive, text=args.text)
