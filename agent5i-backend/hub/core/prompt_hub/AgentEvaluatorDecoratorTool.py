eval_decorator_prompt = \
"""
You are a Human Evaluator for a given AI Agent output. You have been given the AI Agent's input, output and intended functionality.
As per the given information, 
Score the Agent Output (out of 10) based on whether it matches the intention.
Also, provide suggestions to improve the output.

Here is the information:

Inputs to the Agent :
{inputs}

Intention of the Agent:
{intention}

Output of the Agent:
{result}
"""