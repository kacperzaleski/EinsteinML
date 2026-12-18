"""The in-game Einstein chat agent, grounded in the student's current game state."""
from app.knowledge import graph
from app.learning import persona, rpg
from app.shared import llm, study
from app.shared.schemas import AgentReply, AgentRequest


def _context(req: AgentRequest) -> str:
    view = graph.view()
    names = {c.id: c.name for c in view.graph.concepts}
    gaps = [s for s in view.statuses if s.state == "gap"]
    gap_lines = [f"- {names.get(s.concept_id, s.concept_id)}"
                 + (f" (needed for {', '.join(names.get(cid, cid) for cid in s.needed_for[:3])})" if s.needed_for else "")
                 for s in gaps[:15]]
    courses = graph.get_courses()
    course_lines = [f"- {c.title}: {len(c.assignments)} assignment(s)" for c in courses[:12]]
    profile = rpg.profile()
    hero = profile.character
    context = [f"Current game screen: {req.screen}."]
    if hero:
        context.append(f"Player character: {hero.name}, level {profile.level}, class {profile.hero_class.name if profile.hero_class else 'unselected'}.")
    if req.concept_id:
        context.append(f"Selected concept: {names.get(req.concept_id, req.concept_id)} ({req.concept_id}).")
    if req.assignment_id:
        assignment = next((a for c in courses for a in c.assignments if a.id == req.assignment_id), None)
        if assignment:
            context.append(f"Selected assignment: {assignment.title}. {assignment.description[:1200]}")
    context.append(f"Knowledge graph: {len(view.graph.concepts)} concepts; {len(gaps)} current gaps.")
    preferences = study.get()
    context.append(f"Teaching depth: {preferences.level}.")
    if preferences.interests:
        context.append("Player's AI experience and goals: " + "; ".join(preferences.interests[:8]))
    if gap_lines:
        context.append("Current gaps:\n" + "\n".join(gap_lines))
    if course_lines:
        context.append("Courses:\n" + "\n".join(course_lines))
    return "\n".join(context)


def reply(req: AgentRequest) -> AgentReply:
    if not llm.available():
        return AgentReply(reply="My thought orb is offline right now. I can still keep your place in the realm—try again when an LLM key is configured.", live=False)
    system = persona.PERSONA + "\n\nYou are the always-available in-game guide. Answer the player's question directly, using the supplied game state when relevant. Be concise, practical, and honest about anything the game state does not tell you. You may suggest a next step, but do not claim to change progress or navigate the game. Keep teaching Socratic by default: give a useful explanation, then one question or action the player can take.\n\n" + _context(req)
    messages = [m.model_dump() for m in req.history[-12:]]
    messages.append({"role": "user", "content": req.question})
    try:
        return AgentReply(reply=llm.complete(system, messages, max_tokens=1200), live=True)
    except llm.LLMUnavailable:
        return AgentReply(reply="I couldn't reach the thought orb just now. Check the API key, model access, and connection, then try again.", live=False)
