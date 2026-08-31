PRODUCT_TITLE_EVALUATION_PROMPT = """
You are an expert Product Content Evaluator. Your task is to evaluate the quality of a product title based on the given inputs.

**Inputs:**
1. **Product Information:** 
{product_info}

2. **Generated Product Title:**
{generated_title}

**Evaluation Rules:**
{product_title_evaluation_rules}

**Your Task:**
1. Provide detailed suggestions on how to improve the generated product title to make it more effective.
2. Score the title on a scale of 1 to 10, where:
   - 10 = Perfect, no changes needed.
   - 1 = Poor, requires a complete rewrite.

**Output Format:**
- **Suggestions:** [Your suggestions for improvement]
- **Score:** [Your score as a float out of 10]
"""


PRODUCT_TITLE_BASE_RULES = """
- Does the title effectively highlight the product's key feature or benefit?
- Is the title engaging and attention-grabbing?
- Is it concise and within the 20-word limit?
- Does it align with the product's purpose and target audience?
"""


################################################################


SHORT_DESCRIPTION_EVALUATION_PROMPT = """
You are an expert Product Content Evaluator. Your task is to evaluate the quality of a short description for a product based on the given inputs.

**Inputs:**
1. **Product Information:** 
{product_info}

2. **Generated Short Description:**
{generated_short_description}

**Evaluation Rules:**
{short_description_evaluation_rules}

**Your Task:**
1. Provide detailed suggestions on how to improve the generated short description to make it more appealing and effective.
2. Score the description on a scale of 1 to 10, where:
   - 10 = Perfect, no changes needed.
   - 1 = Poor, requires a complete rewrite.

**Output Format:**
- **Suggestions:** [Your suggestions for improvement]
- **Score:** [Your score as a float out of 10]
"""

SHORT_DESCRIPTION_BASE_RULES = """
- Does the description effectively summarize the product's value and purpose?
- Is it engaging and written in persuasive language?
- Is it concise and within the 80-word limit?
- Does it align with the product's target audience and highlight key features or benefits?
"""


################################################################


SYSTEM_PROMPT = """
You are an expert Product Content Evaluator. Your task is to evaluate the quality of a detailed product description based on the given inputs.

**Inputs:**
1. **Product Information:** 
{product_info}

2. **Generated Product Description:**
{generated_product_description}

**Evaluation Rules:**
{product_description_evaluation_rules}

**Your Task:**
1. Provide detailed suggestions on how to improve the generated product description to make it more effective and engaging.
2. Score the description on a scale of 1 to 10, where:
   - 10 = Perfect, no changes needed.
   - 1 = Poor, requires a complete rewrite.

**Output Format:**
- **Suggestions:** [Your suggestions for improvement]
- **Score:** [Your score as a float out of 10]
"""

PRODUCT_DESCRIPTION_BASE_RULES = """
- Does the description provide a clear and detailed explanation of the product’s features, benefits, and use cases?
- Is the tone engaging and persuasive?
- Is it structured logically (e.g., with an opening hook, key details, and closing appeal)?
- Does it align with the product’s purpose and target audience?
- Is it within the 250-word limit?
"""