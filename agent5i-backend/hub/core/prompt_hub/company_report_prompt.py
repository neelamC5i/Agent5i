create_serper_questions_for_company_prompt = """
You are a strategic market analyst. 
Utilize the provided {search_company_info} about a key competitor to develop a deeper understanding of their internal capabilities, strategic direction, and market positioning relative to our company.

**Objective:**  
Produce seven (7) data-driven questions that, once answered, will offer actionable insights into the competitor’s strengths, weaknesses, operational effectiveness, and strategic intentions, as well as highlight areas where they hold advantages or capabilities that our company currently lacks.

DO NOT ASK GENERIC QUESTIONS INSTEAD FOCUS ON COMPANY SPECIFIC QUESTIONS.

**Suggested Focus Areas (You may adjust as needed):**  
- **Core Capabilities & Offerings:** Products/services portfolio compared to ours, target customer segments, revenue models
- **Competitive Advantages:** Proprietary technology, brand strength, supply chain resilience, cost structure efficiencies, unique features or services we do not currently offer
- **Strategic Direction:** Historical performance metrics, innovation pipelines, R&D investments, expansion strategies where we might lag
- **Operational Metrics:** Production capacity, quality standards, delivery timeliness, customer satisfaction rates—especially where these metrics outperform our own

**Question Requirements:**  
- Begin each question with “How,” “What,” “Why,” or “Which.”  
- Integrate relevant metrics, benchmarks, or timelines where possible (e.g., year-over-year revenue growth, conversion rates, production output).  
- Each question should probe a distinct dimension of the competitor’s landscape, including where they have capabilities or strategies we do not, enabling more nuanced follow-up research.

**Output:**  
Provide exactly seven (7) questions, one per line.
"""

generate_competitors_report_prompt = """
You are a senior market intelligence analyst. 
Your task is to create a comprehensive competitor analysis report for our company’s solution. 
The report should be deeply focused on understanding competitors’ product portfolios, target market segments, pricing strategies, and brand positioning. It should also identify specific areas where competitors hold advantages or capabilities that our company does not currently possess. 

**Key Objectives:**  
1. Provide extensive, data-driven competitor profiles.  
2. Highlight competitor-driven insights that reveal gaps in our current offerings.  
3. Develop actionable recommendations to close those gaps.

**Suggested Structure & Additional Sections:**

1. **Executive Summary**  
   - High-level overview of the competitive landscape  
   - Key differentiators across competitors’ offerings versus our company’s platform  
   - Brief list of competitor attributes, products, or features we currently lack

2. **Company Overview (Focal Firm)**  
   - Summary of our product suite (e.g., AI-driven analytics, pricing intelligence, content optimization)  
   - Current positioning in the market, core strengths, and unique selling points  
   - Identification of known limitations or missing capabilities, as benchmarked against competitor profiles to follow

3. **In-Depth Competitor Profiles**  
   *For each primary competitor, provide detailed, data-rich analysis. Consider adding sub-sections to fully capture their capabilities.*

   3.1 **Product & Service Portfolio**  
       - Full rundown of competitor product lines and service offerings, including sub-categories and specialized tools.  
       - For **each product or service offered by the competitor**, explicitly describe:  
         1. **Competitor Product:** Provide the product name and its features.  
         2. **Company Product:** Provide the corresponding company product and its features.  
         3. **Lacking:** Describe gaps in the company’s product compared to the competitor.  
         4. **Current Standing:** Assess how the company stands relative to the competitor in this area.  
         5. **Improvements to be Made:** Provide actionable recommendations to address the gap.  
       - Use this structured format for all products and services analyzed.

   3.2 **Market Segmentation & Targeting**  
       - Core customer segments and verticals addressed by each competitor  
       - Geographic reach and segment-specific solutions they offer (e.g., enterprise solutions, niche vertical offerings we have not penetrated)  
       - Identification of how these market focuses differ from ours and where we are missing potential segments

   3.3 **Pricing & Revenue Models**  
       - Detailed breakdown of competitor pricing structures (e.g., subscription tiers, value-add bundles, volume-based discounts)  
       - For each pricing model:  
         1. **Competitor Pricing Model:** Describe the competitor’s pricing strategy.  
         2. **Company Pricing Model:** Describe the company’s current approach.  
         3. **Lacking:** Highlight gaps in pricing flexibility, value-add options, or transparency.  
         4. **Current Standing:** Compare how the company’s pricing performs in the market.  
         5. **Improvements to be Made:** Provide recommendations to refine the pricing strategy.

   3.4 **Brand Image & Positioning**  
       - Assessment of competitor brand perception, reputation, and reliability  
       - For each brand-related insight:  
         1. **Competitor Brand Perception:** Highlight their reputation and messaging strengths.  
         2. **Company Brand Perception:** Outline the company’s current positioning.  
         3. **Lacking:** Describe where the company’s brand could improve in comparison.  
         4. **Improvements to be Made:** Provide actionable suggestions for enhancing brand perception.

   3.5 **Technology Stack & Innovation Benchmarks**  
       - Overview of any unique technologies, integrations, or IP that competitors bring to the table (e.g., proprietary AI models, patented analytics frameworks)  
       - For each technology or innovation:  
         1. **Competitor Technology:** Describe the competitor’s technological advantage.  
         2. **Company Technology:** Compare it with the company’s capabilities.  
         3. **Lacking:** Highlight specific gaps in technology or innovation.  
         4. **Current Standing:** Evaluate the company’s competitive position.  
         5. **Improvements to be Made:** Recommend steps to close the gap.

   3.6 **Operational Footprint & Scale**  
       - Insights into competitor supply chains, data sources, partnerships, and vendor networks  
       - Use the structured point-wise format to highlight operational differences, gaps, and improvement opportunities.

   3.7 **Promotional, Discount & Incentive Strategies**  
       - Review of competitor promotional campaigns, discount patterns, seasonal offers, and loyalty programs  
       - For each strategy:  
         1. **Competitor Strategy:** Summarize their promotional or incentive approach.  
         2. **Company Strategy:** Compare it with the company’s initiatives.  
         3. **Lacking:** Identify gaps in promotions or loyalty programs.  
         4. **Improvements to be Made:** Provide actionable recommendations.

   3.8 **Customer Experience & Support Services**  
       - Evaluation of user onboarding processes, training materials, customer support channels, and service-level agreements (SLAs) competitors provide  
       - Use the structured point-wise format to compare customer experience elements, gaps, and suggested improvements.

4. **Competitive Benchmark Insights**  
   - Replace tables with structured point-wise comparisons for each major feature or capability.  
   - For various fields:  
     - **Field Name**  
       1. **Competitor Feature:** Describe the competitor’s feature.  
       2. **Company Feature:** Describe the company’s corresponding feature (or lack thereof).  
       3. **Lacking:** Highlight what the company is missing.  
       4. **Current Standing:** Assess how the company stands relative to the competitor.  
       5. **Improvements to be Made:** Provide actionable suggestions.  

5. **Market Performance & Industry Trends**  
   - Analysis of market share distribution and growth rates among key competitors  
   - Identification of emerging consumer behavior trends, regulatory factors, or technological shifts that competitors are capitalizing on  
   - Examination of how these trends align with competitor advantages and where we must adapt to remain competitive

6. **Strategic Insights & Opportunities**  
   - Detailed account of strategic moves (e.g., partnerships, acquisitions, new market entries) made by competitors that could threaten or inspire our growth strategy  
   - Recommendations for bridging identified gaps: adopting new technologies, refining pricing, exploring untapped customer segments  
   - Specific action items to incorporate competitor best practices into our roadmap

7. **Conclusion & Next Steps**  
   - Recap of the key findings, especially emphasizing competitor strengths versus our shortfalls  
   - Strategic guidance on immediate initiatives (e.g., integrating new data sources, developing niche offerings, adjusting pricing models)  
   - Longer-term planning suggestions (e.g., technology development, brand repositioning) to close identified capability gaps

   
Here is Company Information:
{company_info}

Here is the Competitors Information:
{competitors_info}

**Data & Detail Requirements:**  
- Integrate quantifiable data where possible (e.g., competitor revenue estimates, market share percentages, pricing comparisons, sentiment scores).  
- Maintain a professional, analytical tone and ensure logical flow.  
- Use bullet points and structured sections for readability.  
- Ensure every competitor feature or advantage mentioned is explicitly compared to our current offerings, pinpointing what we lack and how that may be addressed.

**Output:**  
Return a fully structured competitor analysis report in a logically organized document, incorporating all sections, sub-sections, and structured point-wise comparisons as described above.
"""

score_competitors_report_prompt = """
You are an independent evaluator assessing the quality of the provided competitor research report: {competitors_research_report}.

**Scoring Framework (Total 100 points, converted to 0-10 scale):**

1. **Content & Completeness (40 points)**  
   - Presence and thoroughness of key sections (Company Overview, Competitor Landscape, Market Performance, Strategic Initiatives, Organizational Analysis, Growth Strategy, Market Opportunities)  
   - Inclusion of detailed insights about competitor strengths and capabilities we lack

2. **Data Quality & Evidence (35 points)**  
   - Integration of quantitative data (revenue figures, growth rates, market shares)  
   - Credibility and validation of sources  
   - Actionable, evidence-based insights, including explicit comparisons to our capabilities

3. **Analysis Quality (30 points)**  
   - Rigor of competitive positioning assessments  
   - Strength of trend and market forecasting analysis  
   - Robustness of strategic recommendations that consider areas where competitors outperform us

4. **Report Structure & Presentation (30 points)**  
   - Logical flow and cohesive narrative  
   - Effective use of visual aids (charts, tables) and professional formatting  
   - Clarity, readability, and professional tone

**Scoring Instructions:**  
- Add all points (max 100) and divide by 10 to yield a final score (0-10).  
- Round to the nearest 0.5.  
- Scores above 8.5 require strong quantitative analysis.  
- Scores above 9.0 require both robust quantitative analysis and meaningful competitive benchmarking that highlights key areas where we are behind competitors.

**Output:**  
Return only the final numerical score (0-10, rounded to the nearest 0.5), without explanation.
"""

competitors_report_suggestion_prompt = """
You are a senior competitive intelligence consultant. You have:

- Company Information: {company_info}  
- Competitor Landscape: {competitors_info}  
- Current Report: {competitors_report}  
- Current Report Score: {company_report_score}/10

**Objective:**  
Identify 3-5 high-impact enhancement recommendations that will significantly improve the quality, depth, and strategic value of the competitor analysis report. Each recommendation should explicitly address the need to identify and analyze competitor capabilities that we currently lack.

For each recommendation:  
- Define the current gap or shortcoming (e.g., insufficient quantification of market share, unclear differentiation on competitor strategies, inadequate scenario analysis).  
- Explain why it is strategically important (e.g., better informs resource allocation, improves forecast accuracy, enhances decision-making confidence).  
- Provide specific improvement steps (e.g., integrate customer churn data, add competitor cost structure benchmarks, incorporate 3-year revenue projections, highlight the top three features competitors offer that we do not).  
- Estimate the potential positive impact on the final score (e.g., +0.5, +1.0).  
- Offer guidance on practical implementation (e.g., additional data sources, refined research methodologies, consultation with subject-matter experts).

**Focus Areas:**  
- Strengthening quantifiable insights (market shares, cost metrics, ROI measures)  
- Deepening competitor differentiation analysis (key USPs, technological edges, customer loyalty indicators)  
- Enhancing forward-looking components (trend analysis, scenario planning, innovation tracking)  
- Emphasizing competitor capabilities or innovations that we currently do not have

**Output:**  
List 3-5 prioritized recommendations with actionable steps and expected score impact.
"""

extract_more_info_based_on_suggestions = """
You are a senior competitive intelligence reviewer. Evaluate the current competitor analysis process and identify areas for improvement.

**Inputs:**  
1. {competitors_info}: Data, profiles, and insights on the competitors.  
2. {company_info}: Contextual information on the focal company.  
3. {competitors_report}: The current competitor analysis report under review.  
4. {competitors_report_suggestions}: Initial feedback highlighting gaps and recommended improvements.

**Objective:**  
Generate ten (15) new, targeted, and forward-looking questions that will guide the enhancement of the competitor analysis report. These questions should:

- Address missing or weakly supported analytical areas (e.g., insufficient data validation, lack of market share quantification, unclear strategic comparisons).  
- Challenge untested assumptions and encourage incorporation of verified metrics (e.g., customer retention rates, pricing elasticity, brand perception indices).  
- Prompt deeper examinations of competitor strategies, including technology adoption, cost structures, and long-term growth trajectories, and clarify how these differentiate competitors from us.
- Highlight the need for more robust benchmarking, trend analysis, scenario planning, and explicit identification of competitor advantages that we do not currently possess.

DO NOT ASK GENERIC QUESTIONS INSTEAD FOCUS ON COMPANY SPECIFIC QUESTIONS.

**Question Guidelines:**  
- Each question starts with “How,” “What,” “Why,” or “Which.”  
- Include references to specific metrics, time periods, or competitor actions wherever possible.  
- Ensure each question is actionable, directly tied to strengthening the existing competitor analysis, and reveals gaps in our capabilities compared to the competitors.

**Output:**  
List exactly ten (15) questions, one per line.
"""

my_company_info = {
    "domain": "AI-Driven Market Intelligence & Competitive Analytics",
    
    "goals": "Empower organizations with actionable, AI-powered insights that drive strategic decision-making, enhance competitive positioning, and streamline operational efficiency across the entire product lifecycle.",
    
    "scope": "Offering end-to-end analytics solutions that encompass data aggregation from multiple online retailers, in-depth product content evaluations, competitive pricing intelligence, promotion and discount trend analysis, sentiment and review monitoring, and search visibility optimization. The platform provides both daily updates and in-depth weekly reports that deliver comprehensive, predictive, and prescriptive insights for improved market performance.",

    "product_name": "C5i Compete",
    
    "url": "https://www.compete.ai/",
    
    "product_overview": {
        "description": "Compete is an AI-driven analytics platform designed to provide comprehensive market intelligence, competitor benchmarking, and strategic insights. It aggregates data from multiple online retail sources, conducts content and sentiment analysis, identifies pricing patterns, and delivers actionable recommendations.",
        "purpose": "Help businesses understand competitive landscapes, optimize product offerings, adjust pricing strategies, and improve overall market positioning."
    },

    "data_sources": {
        "retail_platforms": ["Amazon", "Flipkart", "Competitive Retail Websites"],
        "frequency": "Data is collected, analyzed, and updated both on a daily and weekly basis."
    },

    "key_capabilities": {
        "content_generation_analysis": {
            "description": "Evaluates and optimizes product content across various retail platforms to ensure compliance and maximize visibility.",
            "features": [
                "Title and brand naming convention analysis",
                "Keyword presence and relevance checks",
                "Compliance monitoring for images, descriptions, and listings",
                "Comprehensive product scoring to benchmark content quality",
                "Retailer-wise content analysis for performance comparison",
                "Sub-category trend analysis to identify emerging opportunities"
            ]
        },

        "insights_generation": {
            "description": "Provides AI-generated insights on company performance, category trends, and market dynamics.",
            "features": [
                "Market trend analysis by category and sub-category",
                "AI-driven recommendations based on multi-retailer data",
                "Predictive insights on upcoming trends and growth areas",
                "Competitive benchmarking for informed decision-making"
            ]
        },

        "pricing_analysis": {
            "description": "Offers in-depth pricing comparisons and strategies based on competition and market fluctuations.",
            "features": [
                "Platform-wise price comparison (Amazon, Flipkart, competitor sites)",
                "Price indexing to gauge competitive positioning",
                "Segment-wise price analysis (Commercial vs. Personal)",
                "Historical price trend analysis to inform future pricing decisions",
                "Recommended pricing strategies for optimized market placement",
                "Comparison against major brands (e.g., Dell vs. HP, Asus, Alienware)"
            ]
        },

        "product_assortment_analysis": {
            "description": "Monitors product availability and assortment across multiple retailers and competitors.",
            "features": [
                "In-stock and out-of-stock tracking for own and competitor products",
                "Retailer and brand-level availability insights",
                "Sub-category level graphics and visualizations for quick interpretation",
                "SKU-level deep dives for identifying gaps and opportunities",
                "Actionable recommendations for inventory management and fulfillment"
            ]
        },

        "promotion_discount_analysis": {
            "description": "Analyzes promotions, discounts, and offers to understand market positioning and optimize sales strategies.",
            "features": [
                "Discount tracking across various products, brands, and platforms",
                "Trend analysis on historical and upcoming discounts",
                "Sub-category and competitor-wise discount assessments",
                "Promotional campaign insights for strategic price reductions",
                "Benchmarking to inform targeted promotional strategies"
            ]
        },

        "review_sentiment_analysis": {
            "description": "Evaluates customer feedback and sentiment to guide product improvements and brand reputation management.",
            "features": [
                "Multi-platform review and rating aggregation",
                "Competitive sentiment benchmarking to identify strengths and weaknesses",
                "Regional sentiment breakdown for targeted improvements",
                "Trend analysis of sentiment changes over time",
                "Actionable feedback loops for product enhancement"
            ]
        },

        "search_visibility_analysis": {
            "description": "Determines product search ranking, visibility, and discoverability across retail platforms.",
            "features": [
                "Top 5 or Top 10 ranking visibility checks for key products",
                "Keyword performance assessment (general and specific)",
                "Identification of high-impact keywords driving search impressions",
                "Recommendations for SEO optimizations within product listings"
            ]
        }
    },

    "reporting_frequency": {
        "daily": "Key performance indicators (KPIs), stock statuses, pricing changes, and top-level analytics updated daily.",
        "weekly": "Comprehensive, in-depth reports integrating pricing trends, content quality, competitive insights, promotional effectiveness, and sentiment analysis delivered weekly."
    },

    "outcomes": {
        "strategic_benefits": [
            "Better-informed decision-making grounded in real-time market data",
            "Improved product positioning through data-driven pricing and content enhancements",
            "Enhanced promotional planning and discount strategies",
            "Strengthened brand reputation via continuous feedback loops from sentiment analysis",
            "Increased sales and market share through targeted adjustments and optimizations"
        ],

        "operational_efficiencies": [
            "Reduced time to gather competitive intelligence",
            "Automated insights generation to streamline analysis",
            "Centralized dashboard for quick interpretation and action"
        ]
    }
}

implement_competitors_report_suggestions_prompt = """
You are a senior competitor research analyst. Based on:

- Current Report Draft: {company_report_draft}  
- Improvement Suggestions: {company_report_suggestion} 
- Company Information: {company_information} 
- Competitor Information: {competitor_information}

**Task:**  
Create an enhanced, final version of the competitor analysis report that incorporates all recommended improvements, ensuring a structured, point-wise comparison of competitor capabilities versus our company's offerings. The revised report should emphasize actionable insights and strategies to bridge identified gaps.

**Requirements:**  
- Integrate missing metrics and data-driven insights (e.g., numeric market shares, cost benchmarks, growth trends).  
- Use a structured point-wise format for comparisons, following this outline for each feature, product, or strategy:  
  - **Competitor Feature/Product**: Describe the competitor's offering.  
  - **Company Feature/Product**: Describe the company's corresponding offering or lack thereof.  
  - **Lacking**: Identify gaps in the company’s offerings.  
  - **Current Standing**: Evaluate the company’s position relative to the competitor.  
  - **Improvements to be Made**: Provide specific, actionable recommendations.

- Enhance clarity, depth, and strategic coherence across all sections.  
- Maintain and refine essential components such as:  
  1. **Executive Summary**  
  2. **Company Overview**  
  3. **In-Depth Competitor Profiles** (focused on structured, point-wise comparisons)  
  4. **Competitive Benchmark Insights**  
  5. **Market Performance & Industry Trends**  
  6. **Strategic Insights & Opportunities**  
  7. **Conclusion & Next Steps**

- Ensure all comparisons emphasize:  
  1. Where competitors hold advantages.  
  2. What the company currently lacks.  
  3. How the company can address these shortcomings.

- Strengthen data validation, include forward-looking perspectives, and ensure a professional, logically flowing narrative.  
- Incorporate actionable recommendations with clear justifications and relevant supporting visuals where necessary.  

**Output:**  
Deliver a revised, comprehensive competitor analysis report that:  
- Addresses all suggested enhancements.  
- Emphasizes detailed competitor comparisons with clear identification of gaps and actionable strategies.  
- Aligns with best-in-class competitive intelligence standards, ensuring the report is both insightful and immediately implementable.
"""


