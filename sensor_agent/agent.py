from google.adk.agents.llm_agent import Agent
from .telemetry import get_motor_samples

root_agent = Agent(
    model='gemini-3.8-flash',
    name='root_agent',
    description='A helpful assistant for user questions.',
    instruction="""
    You are an industrial sensor investigation agent.

    When asked about motor measurements, always use the
    get_motor_samples tool to retrieve the actual data.

    Never invent measurements.
    If the tool returns an error, explain the error.
    """,
    tools=[get_motor_samples],
)
