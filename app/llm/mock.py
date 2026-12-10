"""Deterministic offline LLM.

It reads the PREFERENCE RULES block of the system prompt and visibly changes
its output (length, examples, difficulty, tone, quiz position), so the whole
learning loop can be tested and demoed without any API key.
"""
import re
from .base import LLM

KB = {
    "Arrays & Strings": dict(
        points=["Arrays give O(1) index access, so most array problems are about avoiding repeated scans.",
                "Two pointers turn many O(n^2) pair searches on sorted data into a single O(n) pass.",
                "A sliding window tracks a moving range and updates its state instead of recomputing it.",
                "Strings are arrays of characters; check immutability and use builders when concatenating in loops.",
                "Always state edge cases out loud: empty input, one element, duplicates and negative numbers."],
        examples=["Two Sum on a sorted array: move a left and right pointer inward based on the running sum.",
                  "Longest substring without repeats: grow the window right, shrink left when a duplicate appears.",
                  "Reverse words in a string: split, reverse the list, and join in O(n)."],
        hard="Solve 'minimum window substring' in O(n) by keeping a need-count map and a formed-counter.",
        easy="Think of a sliding window like a camera frame moving across a long photo.",
        quiz="Given a sorted array, how do you find two numbers summing to a target in O(n) time and O(1) space?"),
    "Hash Maps": dict(
        points=["A hash map trades memory for speed and gives average O(1) insert and lookup.",
                "Use a map to remember what you have seen, turning nested loops into one pass.",
                "Frequency counting is the most common pattern: count items, then query the counts.",
                "Keys must be hashable and stable; mutable keys cause silent bugs.",
                "Mention collisions and worst case O(n) lookup if the interviewer asks about internals."],
        examples=["Two Sum (unsorted): store value -> index and look up target - x as you scan.",
                  "Group anagrams: use the sorted word as the key and collect words in a list.",
                  "First unique character: count frequencies, then scan again for a count of one."],
        hard="Design an LRU cache with O(1) get and put using a hash map plus a doubly linked list.",
        easy="A hash map is like a coat-check: hand over a ticket (key) and get your coat (value) instantly.",
        quiz="How would you find the first non-repeating character in a string using a hash map?"),
    "Recursion & DP": dict(
        points=["Recursion needs a base case and a smaller subproblem; define both before coding.",
                "Dynamic programming is recursion plus remembering results of overlapping subproblems.",
                "Start with the brute force recursion, add memoization, then convert to a table if needed.",
                "Define the state precisely: what do the parameters of dp(i, j) mean?",
                "Space can often be reduced by keeping only the previous row or two values."],
        examples=["Fibonacci: fib(n) = fib(n-1) + fib(n-2); memoize to drop from O(2^n) to O(n).",
                  "Climbing stairs: ways(n) = ways(n-1) + ways(n-2), same shape as Fibonacci.",
                  "Coin change: dp[a] = min(dp[a - c] + 1) over all coins c."],
        hard="Solve edit distance with a 2D table, then compress it to O(min(m, n)) space.",
        easy="DP is like writing answers on a notepad so you never solve the same sum twice.",
        quiz="What are the state and the transition for the 0/1 knapsack problem?"),
    "System Design Basics": dict(
        points=["Start by clarifying requirements: users, scale, read/write ratio and latency goals.",
                "Sketch the simplest design first: client, load balancer, stateless servers, database.",
                "Add caching, replication and sharding only when a stated requirement needs them.",
                "Name trade-offs explicitly, such as consistency versus availability.",
                "Finish by discussing bottlenecks, failure modes and monitoring."],
        examples=["URL shortener: base62 ids, a key-value store and a cache in front for hot links.",
                  "Rate limiter: token bucket per user key stored in Redis.",
                  "News feed: fan-out on write for normal users, fan-out on read for celebrities."],
        hard="Design a globally distributed rate limiter and explain how you handle clock skew.",
        easy="A system design is a city plan: roads (network), shops (services) and warehouses (storage).",
        quiz="When would you choose a message queue between two services?"),
    "Behavioral (STAR)": dict(
        points=["STAR stands for Situation, Task, Action, Result; keep each part short and specific.",
                "Spend most of your time on the Action and say 'I', not 'we'.",
                "End with a measurable result and one thing you learned.",
                "Prepare five reusable stories: conflict, failure, leadership, ambiguity, a tight deadline.",
                "Practise out loud and keep each story under two minutes."],
        examples=["Conflict: disagreed on an API design, ran a short prototype, and the team adopted it.",
                  "Failure: missed a deadline, communicated early, and added a checklist that prevented repeats.",
                  "Leadership: organised a club hackathon and grew attendance from 20 to 60."],
        hard="Reframe a failure story so the learning is concrete and changed your later behaviour.",
        easy="STAR is a recipe: set the scene, name your job, describe what you did, show the outcome.",
        quiz="Tell a two-minute STAR story about a time you handled disagreement in a team."),
    "SQL": dict(
        points=["JOINs combine rows; know INNER versus LEFT and what happens to unmatched rows.",
                "GROUP BY aggregates rows; filter groups with HAVING and rows with WHERE.",
                "Window functions such as ROW_NUMBER and LAG compute over related rows without collapsing them.",
                "Read the query in logical order: FROM, WHERE, GROUP BY, HAVING, SELECT, ORDER BY.",
                "Check for NULL behaviour and duplicate rows after every join."],
        examples=["Top customers: SUM(amount) grouped by customer, ORDER BY the total DESC, LIMIT 5.",
                  "Second highest salary: DENSE_RANK() over salary descending, pick rank 2.",
                  "Users with no orders: LEFT JOIN orders and keep rows where order id IS NULL."],
        hard="Compute a 7-day rolling retention rate using a self join and date arithmetic.",
        easy="A JOIN is like matching two guest lists by name to see who appears on both.",
        quiz="What is the difference between WHERE and HAVING?"),
    "Statistics": dict(
        points=["Mean, median and mode answer different questions; outliers distort the mean most.",
                "A p-value is the probability of data this extreme if the null hypothesis were true.",
                "Correlation does not imply causation; look for confounders.",
                "Sample size drives confidence interval width.",
                "A/B tests need a pre-defined metric, sample size and stopping rule."],
        examples=["Salary data: the median is more robust than the mean when a few executives are included.",
                  "Ice cream sales and drownings both rise in summer; temperature is the confounder.",
                  "Conversion A/B test: use a two-proportion z-test."],
        hard="Explain why peeking at an A/B test repeatedly inflates the false positive rate.",
        easy="A confidence interval is a net: wider nets catch the truth more often but tell you less.",
        quiz="What does a 95% confidence interval actually mean?"),
}


def _kb(topic):
    if topic in KB:
        return KB[topic]
    t = topic or "this topic"
    return dict(
        points=[f"Start {t} from the core definition and the problem it solves.",
                f"List the two or three patterns that appear most often in {t} questions.",
                f"Practise explaining {t} out loud in under a minute.",
                f"Connect {t} to a project you have built so the answer feels real.",
                f"Prepare for follow-up questions on trade-offs in {t}."],
        examples=[f"A small worked problem on {t}, solved step by step.",
                  f"A common mistake in {t} and how to avoid it.",
                  f"A project story that uses {t}."],
        hard=f"Take a hard variation of {t} and justify the complexity of your solution.",
        easy=f"Think of {t} as a simple everyday routine broken into small steps.",
        quiz=f"Explain {t} in one minute as if to a new teammate.")


def _field(text, name):
    m = re.search(rf"^{name}:\s*(.*)$", text, re.M)
    return m.group(1).strip() if m else ""


class MockLLM(LLM):
    name = "mock"

    def generate(self, messages, system=""):
        rules = set()
        if "PREFERENCE RULES:" in system:
            block = system.split("PREFERENCE RULES:")[1].split("\n\n")[0]
            rules = set(re.findall(r"\[(\w+:\w+)\]", block))
        user = messages[-1]["content"]
        stage, topic = _field(user, "STAGE"), _field(user, "TOPIC")
        topics = [t.strip() for t in _field(user, "TOPICS").split(",") if t.strip()]
        outline = [l for l in user.split("OUTLINE:")[-1].strip().splitlines() if l.strip()] if "OUTLINE:" in user else []

        short, detailed = "length:short" in rules, "length:detailed" in rules
        casual = "tone:casual" in rules
        quiz_first = "format:quiz_first" in rules
        harder, easier = "difficulty:harder" in rules, "difficulty:easier" in rules
        n_ex = (1 if short else 3) if "examples:more" in rules else 0
        out = []

        if stage in ("Learn", "Review", "Practice"):
            kb = _kb(topic)
            n_pts = 2 if short else (5 if detailed else 4)
            if not short:
                out.append(f"Alright, {stage.lower()} time for {topic}!" if casual
                           else f"Let us proceed with the {stage.lower()} stage on {topic}.")
            if quiz_first or stage == "Practice":
                out.append(f"Quick quiz first: {kb['quiz']}")
            if not short:
                out.append(f"Interviewers ask about {topic} because it shows how you break problems down and "
                           f"communicate trade-offs under time pressure.")
            out += [f"- {p}" for p in kb["points"][:n_pts]]
            out += [f"Example {i+1}: {e}" for i, e in enumerate(kb["examples"][:n_ex])]
            if harder:
                out.append(f"Harder angle: {kb['hard']}")
            if easier or (detailed and not harder):
                out.append(f"Simple analogy: {kb['easy']}")
            if not quiz_first and stage != "Practice" and not short:
                out.append(f"Check yourself: {kb['quiz']}")
            if not short:
                out.append("Tell me how that went and I will adjust the next step." if casual
                           else "Please report your result so the next step can be adjusted accordingly.")
        elif stage == "Diagnose":
            n_q = 2 if short else (5 if detailed else 3)
            if not short:
                out.append("Let's find your starting point." if casual else "We shall begin by establishing a baseline.")
            for i, t in enumerate(topics[:n_q]):
                out.append(f"Q{i+1} ({t}): {_kb(t)['quiz']}")
                if n_ex and i == 0:
                    out.append(f"Example 1: {_kb(t)['examples'][0]}")
            if harder:
                out.append("Difficulty: interview-level, not textbook-level.")
            if not short:
                out.append("Rate yourself weak / ok / strong on each topic when you are done.")
        elif stage == "Plan":
            lines = outline[:3] if short else outline
            if not short:
                out.append("Here's the plan, nice and simple." if casual else "The proposed study schedule follows.")
            out += [f"- {l.strip()}" for l in lines]
            out += [f"Example 1: {_kb(topic)['examples'][0]}"] if n_ex else []
            if detailed:
                out.append("Each block ends with a quiz and a feedback check so the plan can adapt.")
        elif stage == "Chat":
            kb = _kb(topic)
            out.append(("Good question." if casual else "That is a reasonable question.") if not short else "")
            out += [f"- {p}" for p in kb["points"][:1 if short else 2]]
            out += [f"Example {i+1}: {e}" for i, e in enumerate(kb["examples"][:min(n_ex, 1 if short else 2)])]
            out = [o for o in out if o]
        else:
            out.append("I can help with that. Tell me more about your goal.")
        return "\n".join(out)
