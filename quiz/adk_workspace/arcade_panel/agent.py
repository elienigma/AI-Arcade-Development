from google.adk.agents import ParallelAgent

from quiz.main import ArcadeAgent, PANEL

question = {
    "question": "Which planet is closest to the Sun?",
    "options": ["Mercury", "Venus", "Earth", "Mars"],
}
root_agent = ParallelAgent(name="arcade_demo_panel", sub_agents=[
    ArcadeAgent(name=name, step=name, payload=question,
                prompt=f"You are the {name}. Return JSON with pick (0–3) and reason.",
                fixture={"pick": index % 4, "reason": "Practice selection."})
    for index, name in enumerate(PANEL)
])
