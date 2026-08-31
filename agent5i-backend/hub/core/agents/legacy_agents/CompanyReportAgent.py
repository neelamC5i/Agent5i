import ast
from dataclasses import dataclass
from typing import Dict, List, Tuple, Any
from hub.core.prompt_hub.company_report_prompt import (create_serper_questions_for_company_prompt, 
                                                       generate_competitors_report_prompt,
                                                       score_competitors_report_prompt,
                                                       competitors_report_suggestion_prompt,
                                                       extract_more_info_based_on_suggestions,
                                                       my_company_info,
                                                       implement_competitors_report_suggestions_prompt)
import os
from langchain_community.tools import Tool
from langchain_community.utilities import GoogleSerperAPIWrapper
from hub.core.llm.base import get_llm_instance
from hub.config import LLM_CONFIG
from langchain.prompts import ChatPromptTemplate
from dotenv import load_dotenv
from hub.core.toolkit.tools.WebsiteCrawlerTool import WebsiteCrawlerTool
from langchain.pydantic_v1 import BaseModel, Field
from langchain_community.callbacks import get_openai_callback
load_dotenv()

# prompts
default_scope = "AI Analytics"
default_my_company_info = ("C5i Compete", str(my_company_info))
default_my_company_urls = ["https://www.compete.ai/"]
default_competitors_urls = {"Profittero" : ["https://www.profitero.com/"]}
default_competitors_info = {"Profittero" : "Profitero is an eCommerce analytics company that leverages AI to enhance digital shelf optimization"}
default_score_threshold = 8.5
default_max_iterations = 4
default_llm_method = "azure_gpt_o1"


# Serper Tool
os.environ["SERPER_API_KEY"] = "0e95a2e28fcb33acc79112fecf5d0f29a889b1d5"
search = GoogleSerperAPIWrapper()
serper_tool = Tool(name = "serper_tool",
                   func = search.run,
                   description = "Web search for any query")

class Score(BaseModel):
    score : float = Field(description = "Score provided to the report.")

@dataclass
class State:
    my_company_extracted_info : Tuple[str] # {name, company_info}
    competitors_extracted_info : Dict[str, str] # {name_i : company_info_i}
    curr_generated_report : str
    curr_report_score : float
    latest_report_suggestions : str
    history : List[Dict[str, Any]] # [{step_i : output_i} for i in range(len(all_steps))]
    best_generated_report : str
    best_generated_score : float
    latest_new_my_company_extracted_info : Tuple[str]
    # latest_new_competitors_extracted_info : List[Dict[str, str]]
    curr_iteration : int # STARTS WITH 0, NO INIT REQUIRED
    scope : str # INPUT
    my_company_info : Tuple[str] # INPUT
    competitors_info : List[Dict[str, str]] # INPUT
    score_threshold : float # INPUT
    max_iterations : int # INPUT
    my_company_urls : List[str] # INPUT
    competitors_urls : Dict[str, List[str]] # INPUT

class CompanyReportAgent():
    def __init__(self, metadata : Dict = {}):
        super().__init__()
        self.scope = metadata.get("scope", default_scope)
        self.user_id = metadata.get("user_id","")

        if "my_company_info" in metadata and len(metadata["my_company_info"]) > 0:
            self.my_company_info = ast.literal_eval(metadata.get("my_company_info"))
        else:
            print(type(default_my_company_info))
            self.my_company_info = default_my_company_info

        if "competitors_info" in metadata and len(metadata.get("competitors_info")) > 0:
            self.competitors_info = ast.literal_eval(metadata.get("competitors_info"))
        else:
            self.competitors_info = ast.literal_eval(str(default_competitors_info))    

        self.score_threshold = float(metadata.get("score_threshold", str(default_score_threshold)))
        self.max_iterations = int(metadata.get("max_iterations", str(default_max_iterations)))

        self.my_company_urls = ast.literal_eval(metadata.get("my_company_urls", str(default_my_company_urls)))
        self.competitors_urls = ast.literal_eval(metadata.get("competitors_urls", str(default_competitors_urls)))
        self.url_depth = int(metadata.get("url_depth", "2"))

        self.setup_state()
        
        self.llm_method = metadata.get("llm_method", default_llm_method)
        self.llm = get_llm_instance(self.llm_method, **LLM_CONFIG[self.llm_method])
        self.simple_llm = get_llm_instance("azure_chatgpt", **LLM_CONFIG["azure_chatgpt"])

        # Passed for previous called tools,  WebSearchTool
        self.my_company_crawled_data = ast.literal_eval(metadata.get("my_company_crawled_data"))
        self.competitors_crawled_data = ast.literal_eval(metadata.get("competitors_crawled_data"))
    
    def setup_state(self):
        my_company_extracted_info = None
        competitors_extracted_info = None
        curr_generated_report = None
        curr_report_score = None
        latest_report_suggestions = None
        history = []
        best_generated_report = None
        best_generated_score = None
        latest_new_my_company_extracted_info = None
        # latest_new_competitors_extracted_info = None
        curr_iteration = 0
        scope = self.scope
        my_company_info = self.my_company_info
        competitors_info = self.competitors_info 
        score_threshold = self.score_threshold
        max_iterations = self.max_iterations
        my_company_urls = self.my_company_urls
        competitors_urls = self.competitors_urls

        assert len(competitors_info) <= 1, "Only 1 competitor allowed as of now."

        self.state = State(
            my_company_extracted_info = my_company_extracted_info,
            competitors_extracted_info = competitors_extracted_info,
            curr_generated_report = curr_generated_report,
            curr_report_score = curr_report_score,
            latest_report_suggestions = latest_report_suggestions,
            history = history,
            best_generated_report = best_generated_report,
            best_generated_score = best_generated_score,
            latest_new_my_company_extracted_info = latest_new_my_company_extracted_info,
            # latest_new_competitors_extracted_info = latest_new_competitors_extracted_info,
            curr_iteration = curr_iteration,
            scope = scope,
            my_company_info = my_company_info,
            competitors_info = competitors_info,
            score_threshold = score_threshold,
            max_iterations = max_iterations,
            my_company_urls = my_company_urls,
            competitors_urls = competitors_urls
        )
        return
    

    #STEP-1
    def search_company_info(self):
        # Extract My company info:
        chain = ChatPromptTemplate.from_template(create_serper_questions_for_company_prompt) | self.simple_llm
        my_company_info_str = f"Company Name : {self.my_company_info[0]}\nCompany Information : {self.my_company_info[1]}"
        my_company_questions = chain.invoke({"search_company_info" : my_company_info_str}).content
        my_company_questions = [q.strip() for q in my_company_questions.split("\n") if q.strip()]
        my_company_name = self.my_company_info[0]
        my_company_extracted_info = ""
        for my_q in my_company_questions:
            my_a = serper_tool.invoke(my_q)
            my_company_extracted_info += str(f"Question : {my_q}\nAnswer : {my_a}\n\n")
        # my_company_web_crawled_info = ast.literal_eval(WebCrawlerTool(metadata = {"urls" : self.my_company_urls, "depth" : self.url_depth})["message"])
        my_company_web_crawled_info = self.my_company_crawled_data
        for url, url_info in my_company_web_crawled_info.items():
            my_company_extracted_info += f"Website Information of the company {my_company_name} from {url} : \n{url_info}\n\n"        
        self.state.my_company_extracted_info = (my_company_name, my_company_extracted_info)

        if self.state.competitors_extracted_info is None:
            self.state.competitors_extracted_info = {}

        for comp_name, comp_info in self.competitors_info.items():
            comp_extracted_info = ""
            comp_info_str = f"Company Name : {comp_name}\nCompany Information : {comp_info}"
            comp_questions = chain.invoke({"search_company_info" : comp_info_str}).content
            comp_questions = [q.strip() for q in comp_questions.split("\n") if q.strip()]
            for my_q in comp_questions:
                my_a = serper_tool.invoke(my_q)
                comp_extracted_info += str(f"Question : {my_q}\nAnswer : {my_a}\n\n")
            
            # comp_urls = self.competitors_urls[comp_name]
            # comp_web_crawled_info = ast.literal_eval(WebCrawlerTool(metadata = {"urls" : comp_urls, "depth" : self.url_depth})["message"])
            comp_web_crawled_info = self.competitors_crawled_data
            for url, url_info in comp_web_crawled_info.items():
                comp_extracted_info += f"Website Information of the company {comp_name} from {url} : \n{url_info}\n\n"        
            self.state.competitors_extracted_info[comp_name] = comp_extracted_info
        
        if self.state.history is None:
            self.state.history = []
        
        self.state.history.append(("Company Information", self.state.my_company_extracted_info))
        self.state.history.append(("Competitor Information", self.state.competitors_extracted_info))
        return
    
    # STEP-2
    def generate_company_analysis_report(self):
        company_info, competitors_info = self.get_company_and_competitors_info()
        if self.state.curr_iteration == 0:
            chain = ChatPromptTemplate.from_template(generate_competitors_report_prompt) | self.llm
            generated_report = chain.invoke({"company_info" : company_info, "competitors_info" : competitors_info}).content
            self.state.curr_generated_report = generated_report
            self.state.history.append(("Generated Company Report", self.state.curr_generated_report))
        else:
            chain = ChatPromptTemplate.from_template(implement_competitors_report_suggestions_prompt) | self.llm
            new_generated_report = chain.invoke({"company_report_draft" : self.state.best_generated_report,
                                                 "company_report_suggestion" : self.state.latest_report_suggestions,
                                                 "company_information" : company_info,
                                                 "competitor_information" : competitors_info}).content
            self.state.curr_generated_report = new_generated_report
            self.state.history.append(("Generated Company Report", self.state.curr_generated_report))
        return

    #STEP-3
    def review_report(self):
        # SCORE THE REPORT
        score_chain = ChatPromptTemplate.from_template(score_competitors_report_prompt) | self.llm
        extract_score_chain = ChatPromptTemplate.from_template("Extract the score out of it. Text : {score}") | self.simple_llm.with_structured_output(Score)
        score = score_chain.invoke({"competitors_research_report" : self.state.curr_generated_report}).content
        score = extract_score_chain.invoke({"score" : score}).score        
        self.state.curr_report_score = score

        company_info, competitors_info = self.get_company_and_competitors_info()
        
        if self.state.curr_iteration == 0:
            # GENERATE REPORT SUGGESTIONS
            suggestion_chain = ChatPromptTemplate.from_template(competitors_report_suggestion_prompt) | self.llm
            suggestions = suggestion_chain.invoke(
                {"company_info" : company_info,
                "competitors_info" : competitors_info,
                "competitors_report" : self.state.curr_generated_report,
                "company_report_score" : self.state.curr_report_score}
            ).content
            self.state.latest_report_suggestions = suggestions

            if self.state.best_generated_report is None:
                self.state.best_generated_report = self.state.curr_generated_report
            if self.state.best_generated_score is None:
                self.state.best_generated_score = self.state.curr_report_score
            
            self.state.history.append(("Latest Generated Report Score", self.state.curr_report_score))
            self.state.history.append(("Latest Generated Report Suggestions", self.state.latest_report_suggestions))
        else:
            if self.state.curr_report_score >= self.state.best_generated_score:
                self.state.best_generated_report = self.state.curr_generated_report
                self.state.best_generated_score = self.state.curr_report_score
            
            # GENERATE REPORT SUGGESTIONS
            suggestion_chain = ChatPromptTemplate.from_template(competitors_report_suggestion_prompt) | self.llm
            suggestions = suggestion_chain.invoke(
                {"company_info" : company_info,
                "competitors_info" : competitors_info,
                "competitors_report" : self.state.best_generated_report,
                "company_report_score" : self.state.best_generated_score}
            ).content
            self.state.latest_report_suggestions = suggestions            
            self.state.history.append(("Latest Generated Report Score", self.state.curr_report_score))
            self.state.history.append(("Latest Generated Report Suggestions", self.state.latest_report_suggestions))
        
        self.state.curr_iteration += 1
        return

    
    #STEP-4
    def extract_more_info(self):
        more_info_chain = ChatPromptTemplate.from_template(extract_more_info_based_on_suggestions) | self.simple_llm
        company_info, competitors_info = self.get_company_and_competitors_info()        
        questions = more_info_chain.invoke({"competitors_info" : competitors_info,
                                            "company_info" : company_info,
                                            "competitors_report" : self.state.best_generated_report,
                                            "competitors_report_suggestions" : self.state.latest_report_suggestions}).content
        questions = questions.split("\n")
        questions = [q.strip() for q in questions if q.strip()]
        print(f"Questions : \n{questions}")
        latest_extracted_info = ""
        for my_q in questions:
            my_a = serper_tool.invoke(my_q)
            latest_extracted_info += str(f"Question : {my_q}\nAnswer : {my_a}\n\n")
        
        if self.state.latest_new_my_company_extracted_info is None:
            self.state.latest_new_my_company_extracted_info = latest_extracted_info
        else:
            self.state.latest_new_my_company_extracted_info += latest_extracted_info
        self.state.history.append(("Latest Extracted Information", self.state.latest_new_my_company_extracted_info))
        return

    def get_company_and_competitors_info(self):
        comp_name = self.state.my_company_info[0]
        company_info = f"""
        Company Name : 
        {comp_name}
        
        Company Information:
        {self.state.my_company_info[1]}

        Company Web extracted Information:
        {self.state.my_company_extracted_info[1]}        
        """

        if self.state.latest_new_my_company_extracted_info is not None:
            company_info += f"""
            
            EXTRA INFORMATION FURTHER EXTRACTED BASED ON PROVIDED SUGGESTIONS:
            {self.state.latest_new_my_company_extracted_info}
            """
        
        competitors_info = ""
        for comp_name in self.state.competitors_info.keys():
            comp_info = f"""
            #################################################
            Competitor Name : 
            {comp_name}

            Competitor Information:
            {self.state.competitors_info[comp_name]}

            Competitor Web extracted Information:
            {self.state.competitors_extracted_info[comp_name]}
            ###################################################
            """
            competitors_info += comp_info
        return company_info, competitors_info

    def execute(self, *args, **kwargs):
        with get_openai_callback() as cb:
            self.search_company_info()
            print("Searching Info completed")
            self.generate_company_analysis_report()
            print("Generated Company Analysis Report")
            self.review_report()
            print("Generated Scores and suggestions")
            print(f"Score : {self.state.best_generated_score}")

            while (
                (self.state.curr_iteration < self.state.max_iterations) 
                and 
                (self.state.best_generated_score < self.state.score_threshold)
            ):
                print(f"Iteration : {self.state.curr_iteration}")
                self.extract_more_info()
                print("Extracted more info.")
                self.generate_company_analysis_report()
                print("Generated Company Analysis Report")
                self.review_report()
                print("Generated Scores and suggestions")
                print(f"Score : {self.state.best_generated_score}")


        output = self.state.best_generated_report
        prompt_tokens = cb.prompt_tokens
        completion_tokens = cb.completion_tokens
        total_tokens = cb.total_tokens
        total_cost = cb.total_cost

        meta_info = {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
            "total_cost": total_cost,
        }

        result = {
            "success": True,
            "message": str(output),
            "metainfo": meta_info
        }

        return result