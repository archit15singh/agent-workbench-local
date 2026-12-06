from crewai import Agent, Crew, LLM, Process, Task

model = LLM(model="openai/qwen3:4b-instruct", base_url="http://127.0.0.1:11518/v1",
            api_key="local-placeholder", temperature=0, timeout=45)
extractor = Agent(role="Record extractor", goal="Extract the exact ticket identifier",
                  backstory="You transcribe identifiers without changes.", llm=model,
                  allow_delegation=False, verbose=False)
reviewer = Agent(role="Record reviewer", goal="Verify the identifier against the ticket",
                 backstory="You only return the requested verification string.", llm=model,
                 allow_delegation=False, verbose=False)
draft = Task(description="The ticket identifier is ACK-204. Output only the identifier.",
             expected_output="ACK-204", agent=extractor)
check = Task(description="Compare the prior result with ACK-204. If it matches, return exactly VERIFIED: ACK-204.",
             expected_output="VERIFIED: ACK-204", agent=reviewer, context=[draft])
result = Crew(agents=[extractor, reviewer], tasks=[draft, check], process=Process.sequential,
              memory=False, verbose=False).kickoff()
assert [t.raw.strip() for t in result.tasks_output] == ["ACK-204", "VERIFIED: ACK-204"], result
print("CrewAI completed two sequential local agents:", [t.raw for t in result.tasks_output])
