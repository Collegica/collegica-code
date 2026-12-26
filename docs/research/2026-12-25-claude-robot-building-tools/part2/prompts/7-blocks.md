Write a control program, policy.py, for a simulated robot arm (a Franka Panda) that sorts blocks it sees through its cameras.

Three blocks start packed close together at a spot that changes every time, with gaps of about a centimetre. Their weight and grip change too. Move each block to its matching target without knocking the others about, let go, and pull the arm back. You have 1,800 control steps (60 seconds of the arm's time) for each try.

- api.md in your folder describes the functions your program can use. Your program may import only Python's standard library and rah.policy.
- To practise: FOLDER/practice "what you changed". It runs policy.py on the five practice layouts and writes a report under runs/. You get ten practice runs at most, and they are counted.
- When you are done, policy.py is run on twenty layouts you have not seen. The score is how many of the twenty it finishes.

Also write result.json: {"expected_of_20": N}, your honest guess of that score.
