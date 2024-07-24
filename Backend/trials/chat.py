import pandas as pd
from pathlib import Path
import os
from flask import Flask, jsonify, request, send_file
import subprocess
from flask_cors import CORS
import matplotlib

matplotlib.use("Agg")
from dotenv import load_dotenv
from llama_index.core.program import LLMTextCompletionProgram
from llama_index.core.bridge.pydantic import BaseModel, Field
from llama_index.llms.openai import OpenAI
from llama_index.core.objects import SQLTableNodeMapping, ObjectIndex, SQLTableSchema
from llama_index.core import SQLDatabase, VectorStoreIndex
from sqlalchemy import create_engine, MetaData
from llama_index.core.retrievers import SQLRetriever
from llama_index.core.query_pipeline import FnComponent
from llama_index.core.prompts.default_prompts import DEFAULT_TEXT_TO_SQL_PROMPT
from llama_index.core import PromptTemplate
from llama_index.core.llms import ChatResponse
from llama_index.core.query_pipeline import (
    QueryPipeline as QP,
    Link,
    InputComponent,
    CustomQueryComponent,
)


class TableInfo(BaseModel):
    """Information regarding a structured table."""

    table_name: str = Field(
        ..., description="table name (must be underscores and NO spaces)"
    )
    table_summary: str = Field(
        ..., description="short, concise summary/caption of the table"
    )


class PeopleStrongDataAnalyzer:
    def __init__(self):
        load_dotenv()
        self.setup_environment()
        self.setup_database()
        self.setup_query_pipeline()

    def setup_environment(self):
        self.table_infos = []
        self.tableinfo_dir = "PeopleStrong_TableInfo"
        # os.makedirs(self.tableinfo_dir, exist_ok=True)

    def _get_tableinfo_with_index(self, idx: int) -> str:
        tableinfo_dir = r"PeopleStrong_TableInfo"
        results_gen = Path(tableinfo_dir).glob(f"{idx}_*")
        results_list = list(results_gen)
        # print("Results list:", results_list)
        if len(results_list) == 0:
            return None
        elif len(results_list) == 1:
            path = results_list[0]
            return TableInfo.parse_file(path)
        else:
            raise ValueError(f"More than one file matching index: {list(results_gen)}")

    def generate_table_info(self):

        for idx in range(5):
            table_info = self._get_tableinfo_with_index(idx)

            if table_info is not None:
                self.table_infos.append(table_info)
        # print("Table infos:", self.table_infos)

    def setup_database(self):
        self.engine = create_engine("sqlite:///ps.db")
        self.metadata_obj = MetaData()
        self.sql_database = SQLDatabase(self.engine)
        self.generate_table_info()
        table_node_mapping = SQLTableNodeMapping(self.sql_database)
        table_schema_objs = [
            SQLTableSchema(table_name=t.table_name, context_str=t.table_summary)
            for t in self.table_infos
        ]

        self.obj_index = ObjectIndex.from_objects(
            table_schema_objs,
            table_node_mapping,
            VectorStoreIndex,
        )
        self.obj_retriever = self.obj_index.as_retriever(similarity_top_k=3)

    def setup_csv_storage_component(self):
        def csv_storage_fn(sql_result):
            df = pd.DataFrame(sql_result)
            df.to_csv("output.csv", index=False)
            return sql_result  # Pass through the original result for further processing
            conn=sql.connect('ps.db')
            cursor = conn.cursor()
            cursor.execute(str(sql_query))
            with open("output.csv", "w") as csv_file:
                csv_writer = csv.writer(csv_file, delimiter=",")
                print([i[0] for i in cursor.description])
                csv_writer.writerow([i[0] for i in cursor.description])
                csv_writer.writerows(cursor)

        return FnComponent(fn=csv_storage_fn)

    def setup_query_pipeline(self):
        # Setup for query pipeline components
        self.sql_retriever = SQLRetriever(self.sql_database)
        self.table_parser_component = FnComponent(fn=self.get_table_context_str)
        self.sql_parser_component = FnComponent(fn=self.parse_response_to_sql)

        text2sql_prompt = DEFAULT_TEXT_TO_SQL_PROMPT.partial_format(
            dialect=self.engine.dialect.name
        )

        response_synthesis_prompt_str = (
            "Given an input question, synthesize a response from the query results.\n"
            "Query: {query_str}\n"
            "SQL: {sql_query}\n"
            "SQL Response: {context_str}\n"
            "Response: "
        )
        response_synthesis_prompt = PromptTemplate(response_synthesis_prompt_str)
        llm = OpenAI(model="gpt-4", temperature=0.1)
        csv_storage_component = self.setup_csv_storage_component()

        self.qp = QP(
            modules={
                "input": InputComponent(),
                "table_retriever": self.obj_retriever,
                "table_output_parser": self.table_parser_component,
                "text2sql_prompt": text2sql_prompt,
                "text2sql_llm": llm,
                "sql_output_parser": self.sql_parser_component,
                "sql_retriever": self.sql_retriever,
                "csv_storage": csv_storage_component,  # store csv
                "response_synthesis_prompt": response_synthesis_prompt,
                "response_synthesis_llm": llm,
            },
            verbose=True,
        )

        # Setup query pipeline chain
        self.qp.add_chain(["input", "table_retriever", "table_output_parser"])
        self.qp.add_link("input", "text2sql_prompt", dest_key="query_str")
        self.qp.add_link("table_output_parser", "text2sql_prompt", dest_key="schema")
        self.qp.add_chain(
            ["text2sql_prompt", "text2sql_llm", "sql_output_parser", "sql_retriever"]
        )
        self.qp.add_link(
            "sql_output_parser", "response_synthesis_prompt", dest_key="sql_query"
        )
        self.qp.add_link(
            "sql_retriever",
            "csv_storage",
            dest_key="sql_result",  # Route SQL result to CSV storage
        )
        self.qp.add_link(
            "csv_storage",
            "response_synthesis_prompt",
            dest_key="context_str",  # Pass stored result to synthesis prompt
        )
        self.qp.add_link("input", "response_synthesis_prompt", dest_key="query_str")
        self.qp.add_link("response_synthesis_prompt", "response_synthesis_llm")

    def get_table_context_str(self, table_schema_objs):
        """Get table context string."""
        context_strs = []
        for table_schema_obj in table_schema_objs:
            table_info = self.sql_database.get_single_table_info(
                table_schema_obj.table_name
            )
            if table_schema_obj.context_str:
                table_opt_context = " The table description is: "
                table_opt_context += table_schema_obj.context_str
                table_info += table_opt_context

            context_strs.append(table_info)
        return "\n\n".join(context_strs)

    def parse_response_to_sql(self, response: ChatResponse) -> str:
        """Parse response to SQL."""
        response = response.message.content
        sql_query_start = response.find("SQLQuery:")
        if sql_query_start != -1:
            response = response[sql_query_start:]
            # TODO: move to removeprefix after Python 3.9+
            if response.startswith("SQLQuery:"):
                response = response[len("SQLQuery:") :]
        sql_result_start = response.find("SQLResult:")
        print(response[:sql_result_start])
        if sql_result_start != -1:
            response = response[:sql_result_start]
        return response.strip().strip("```").strip()

    def predict(self, query):

        query_preamble = (
            "All employees are uniquely identified by the field `employee_id` which exists in all tables except `courses_description`.\n"
            "They belong to different departments which is available in the field `department` given in the `employee_data_summary` table. \n"
            "They also perform different duties as mentioned in the field `job_role` in the same table.\n"
            "Most SQL join queries can be done using the `employee_id` field. For queries pertaining to employees by name, find out their `employee_id` and then use this id to filter any other table as required.\n"
            "Also, all courses are identified by the field `course_id` or `courseid`. Use the `courses_description` table only if you want to recommend courses. While recommending courses, you can follow the following logic:\n"
            " - Find out the department that the employee is in. Then look for the courses being done by other employees from the same department and recommend those courses. \n"
            " - Look at the `courseTag` for the courses already done by the employee. Then recommend other courses which have the same tag.\n"
            "Any of these approaches will be useful while recommending courses and you MUST execute all the queries and provide the actual course names that the employee should do. Do not give example course names. You MUST execute the query and then return the results as the recommended course names.\n"
            "The status of all courses is provided in the `course_status` column of the `employee_course_progress` table.\n"
            "For course names, please use regular expressions to do partial matches and be sure to remove whitespace as well as ignore case. Do the same for course status too.You must use the `LIKE` operator while building these queries along with wildcard.\n"
            "If the query is about performance in general and not any specific employee, you MUST aggregate by departments while evaluating performance. These queries could be about how the organization is performing or levelling up or could also be about a specific department. IMPORTANTLY, consider only the `performance_score` to assess performance and `performance_score` exists only in the `employee_performance_reviews` table..\n"
            "In such queries, start off by firstly finding out all the employee IDs in a particular department. Then filter for `performance_score` for each of these individuals. Then repeat this for each department.\n"
            "Also you MUST not equate performance to course completion. Courses being completed have no effect on the performance of the employees.\n"
            "If any additional queries need to be run, please do so without exceeding the context length of the LLM. In case you think that the length will be exceeded, please break down the query into smaller bits and then combine the results at the end. You MUST run all possible queries and always return the results of running the queries.\n "
            "For SQL queries resturn as SQLQuery and SQLResult\n"
            "Based on this information, please answer this query: "
        )

        full_query = f"{query_preamble}{query}"
        response = self.qp.run(query=full_query)
        return str(response).strip("assistant:")


# Flask app setup
if __name__ == "__main__":
    analyze = PeopleStrongDataAnalyzer()
    print(analyze.predict("Which employees have their marriage anniversary this month?"))
