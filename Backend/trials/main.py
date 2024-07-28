from flask import Flask, jsonify, request, send_file
from flask_cors import CORS

from chat import PeopleStrongDataAnalyzer
from visualize import Visualizer
from llama_index.core.objects import (
    SQLTableNodeMapping,
    ObjectIndex,
    SQLTableSchema,
)
from llama_index.core import SQLDatabase, VectorStoreIndex
from sqlalchemy import create_engine, MetaData
from llama_index.core.objects import (
    SQLTableNodeMapping,
    ObjectIndex,
    SQLTableSchema,
)
from llama_index.core import SQLDatabase, VectorStoreIndex
from sqlalchemy import create_engine, MetaData
import os
import json
import pandas as pd
from pathlib import Path
from llama_index.core.bridge.pydantic import BaseModel, Field
from llama_index.llms.openai import OpenAI
from llama_index.core.retrievers import SQLRetriever
from typing import List
from llama_index.core.query_pipeline import FnComponent
import sqlite3 as sql
import csv

from llama_index.core.prompts.default_prompts import DEFAULT_TEXT_TO_SQL_PROMPT
from llama_index.core import PromptTemplate
from llama_index.core.query_pipeline import FnComponent
from llama_index.core.llms import ChatResponse
from typing import Dict, Any

from sqlalchemy.sql.expression import text
from sqlalchemy.exc import SQLAlchemyError
from llama_index.core.query_pipeline import (
    QueryPipeline as QP,
    Link,
    InputComponent,
    CustomQueryComponent,
)

tableinfo_dir = "PeopleStrong_TableInfo"



class TableInfo(BaseModel):
    """Information regarding a structured table."""

    table_name: str = Field(
        ..., description="table name (must be underscores and NO spaces)"
    )
    table_summary: str = Field(
        ..., description="short, concise summary/caption of the table"
    )
#this component is used for parsing the table information that is, the table name and the table summary


def _get_tableinfo_with_index(idx: int) -> str:
    results_gen = Path(tableinfo_dir).glob(f"{idx}_*")
    results_list = list(results_gen)
    if len(results_list) == 0:
        return None
    elif len(results_list) == 1:
        path = results_list[0]
        return TableInfo.parse_file(path)
    else:
        raise ValueError(f"More than one file matching index: {list(results_gen)}")
#this function is used to get the table information from the tableinfo directory

# Initialize an empty list to store table information
table_infos = []

for idx in range(4):
    table_info = _get_tableinfo_with_index(idx)
    if table_info is not None:
        table_infos.append(table_info)

# Initialize the SQL database
engine = create_engine("sqlite:///ps.db")
metadata_obj = MetaData()
sql_database = SQLDatabase(engine)


table_node_mapping = SQLTableNodeMapping(sql_database)
table_schema_objs = [
    SQLTableSchema(table_name=t.table_name, context_str=t.table_summary)
    for t in table_infos  
]  # add a SQLTableSchema for each table

obj_index = ObjectIndex.from_objects(
    table_schema_objs,
    table_node_mapping,
    VectorStoreIndex,
)
# this obj_index is used to index the table schema objects

obj_retriever = obj_index.as_retriever(similarity_top_k=3)
# this retriever is used to retrieve the table schema objects based on the similarity which means it will return the top 3 similar table schema objects

# Initialize the SQL retriever
sql_retriever = SQLRetriever(sql_database)


def get_table_context_str(table_schema_objs: List[SQLTableSchema]):
    """Get table context string."""
    context_strs = []
    for table_schema_obj in table_schema_objs:
        table_info = sql_database.get_single_table_info(table_schema_obj.table_name)
        if table_schema_obj.context_str:
            table_opt_context = " The table description is: "
            table_opt_context += table_schema_obj.context_str
            table_info += table_opt_context

        context_strs.append(table_info)
    return "\n\n".join(context_strs)
# this function is used to get the table context string which is the table information


table_parser_component = FnComponent(fn=get_table_context_str)
# this component is used to parse the table information


def export_to_csv(sql_query):
    conn = sql.connect("ps.db")
    cursor = conn.cursor()
    cursor.execute(str(sql_query))
    with open("output.csv", "w") as csv_file:
        csv_writer = csv.writer(csv_file, delimiter=",")
        print([i[0] for i in cursor.description])
        csv_writer.writerow([i[0] for i in cursor.description])
        csv_writer.writerows(cursor)
# this function is used to export the data to a csv file from the database


def parse_response_to_sql(response: ChatResponse) -> Dict[str, str]:
    """Parse response to SQL."""
    content = response.message.content
    print("Raw response:", content)

    # Find the SQL query
    sql_query_start = content.find("SQLQuery:")
    sql_query_end = content.find("SQLResult:")

    if sql_query_start != -1 and sql_query_end != -1:
        sql_query = content[sql_query_start:sql_query_end]
    elif sql_query_start != -1:
        sql_query = content[sql_query_start:]
    else:
        raise ValueError("No SQL query found in the response")

    # Clean up the SQL query
    sql_query = sql_query.replace("SQLQuery:", "").strip()
    sql_query = sql_query.strip("```sql").strip("```").strip()

    print("Parsed SQL query:", sql_query)
    return {"sql_query": sql_query, "full_response": content}
# this function can be broken down
# first part is to parse the response to sql using the chat response
# second part is to find the sql query
# third part is to clean up the sql query
# fourth part is to print the parsed sql query


sql_parser_component = FnComponent(fn=parse_response_to_sql)
# this component is used to parse the response to sql

text2sql_prompt = DEFAULT_TEXT_TO_SQL_PROMPT.partial_format(dialect=engine.dialect.name)
# here dialect means the type of database that is being used. In this case, it is sqlite3
# this prompt is used to convert text to sql
# default_text_to_sql_prompt is a default prompt that is used to convert text to sql


def execute_sql_and_save_csv(input_dict: Dict[str, str]) -> Dict[str, Any]:
    sql_query = input_dict["sql_query"]
    csv_path = "output.csv"
    try:
        with engine.connect() as connection:
            result = connection.execute(text(sql_query))
            results = result.fetchall()

        with open(csv_path, "w", newline="") as csv_file:
            csv_writer = csv.writer(csv_file)
            csv_writer.writerow([col for col in result.keys()])
            csv_writer.writerows(results)

        return {
            "csv_path": csv_path,
            "sql_results": results,
            "full_response": input_dict["full_response"],
        }
    except SQLAlchemyError as e:
        print(f"An error occurred: {e}")
        return {
            "csv_path": None,
            "sql_results": None,
            "error": str(e),
            "full_response": input_dict["full_response"],
        }
# this function is used to execute the sql query and save the results to a csv file


sql_executor_component = FnComponent(fn=execute_sql_and_save_csv)
# this component is used to execute the sql query and save the results to a csv file


response_synthesis_prompt_str = (
    "Given an input question, synthesize a response from the query results.\n"
    "Query: {query_str}\n"
    "Full Response: {full_response}\n"
    "SQL Results: {sql_results}\n"
    "CSV File Path: {csv_path}\n"
    "Response: "
)
# this in simple to a five year old can be broken down as follows
# first part is the query
# second part is the full response
# third part is the sql results
# fourth part is the csv file path


response_synthesis_prompt = PromptTemplate(
    response_synthesis_prompt_str,
)
# this prompt is used to synthesize a response from the query results

llm = OpenAI(model="gpt-4o")

qp = QP(
    modules={
        "input": InputComponent(),
        "table_retriever": obj_retriever,
        "table_output_parser": table_parser_component,
        "text2sql_prompt": text2sql_prompt,
        "text2sql_llm": llm,
        "sql_output_parser": sql_parser_component,
        "sql_executor": sql_executor_component,
        "response_synthesis_prompt": response_synthesis_prompt,
        "response_synthesis_llm": llm,
    },
    verbose=True,
)
# this can be explained to a five year old as 

qp.add_chain(["input", "table_retriever", "table_output_parser"])
qp.add_link("input", "text2sql_prompt", dest_key="query_str")
qp.add_link("table_output_parser", "text2sql_prompt", dest_key="schema")
qp.add_chain(["text2sql_prompt", "text2sql_llm", "sql_output_parser", "sql_executor"])
qp.add_link("sql_executor", "response_synthesis_prompt", dest_key="full_response")
qp.add_link("sql_executor", "response_synthesis_prompt", dest_key="csv_path")
qp.add_link("sql_executor", "response_synthesis_prompt", dest_key="sql_results")
qp.add_link("input", "response_synthesis_prompt", dest_key="query_str")
qp.add_link("response_synthesis_prompt", "response_synthesis_llm")
# this is the query pipeline that is used to process the query
# the query pipeline is a sequence of components that are used to process the query
# the parts are
# first part is the input for example the query
# second part is the table retriever which retrieves the table information
# third part is the table output parser which parses the table information 
# fourth part is the text to sql prompt which converts text to sql
# fifth part is the text to sql llm which is the model that converts text to sql
# sixth part is the sql output parser which parses the sql output
# seventh part is the sql executor which executes the sql query
# eighth part is the response synthesis prompt which synthesizes the response from the query results
# ninth part is the response synthesis llm which is the model that synthesizes the response from the query results
# the add_chain function is used to add a chain of components to the query pipeline
# the add_link function is used to add a link between two components in the query pipeline
# the dest_key is the key that is used to store the output of the component in the query pipeline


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
    "Based on this information, please answer this query: "
)

from lida import Manager, llm
from llama_index.agent.openai import OpenAIAssistantAgent


from lida import Manager, llm
from llama_index.agent.openai import OpenAIAssistantAgent


def visualization(user):
    lida = Manager()  # palm, cohere ..
    summary = lida.summarize("output.csv")
    goals = lida.goals(summary, n=5)  # generate goals

    agent = OpenAIAssistantAgent.from_new(
        name="Goal decider",
        instructions="""I already have the data. You just need to choose the goal whose visualization would ideally be the best way to depict 
        the answer to the question and then give only the corresponding index number. Do not modify the goals. Just give me an index number
        of whichever goal is the closest. Dont say anything else just give me a serial number as output.""",
        instructions_prefix=f"You have the following options for choosing as a goal: \n{goals}",
        model="gpt-4o",
    )

    index = agent.chat(
        f"This is the question: {user}. You have to to give an index number of the goal which is simply better than others. the output format: a single integer and nothing else."
    )

    charts = lida.visualize(
        summary=summary, goal=goals[int(str(index))], library="matplotlib"
    )
    instructions = [
        "dont let labels overlap and make the entire graph have dimensions 300 by 300"
    ]
    charts = lida.edit(code=charts[0].code, summary=summary, instructions=instructions)

    return charts[0]
# this function is used to visualize the data
# the first part is to summarize the data of the output.csv file
# the second part is to generate goals from the summary like what is the best way to visualize the data
# the third part is to create an agent which is the openai assistant agent
# the fourth part is to chat with the agent
# the fifth part is to visualize the data based on the goal that is chosen by the user


app = Flask(__name__)
CORS(app)


@app.route("/answer", methods=["POST"])
def index():
    try:
        data = request.get_json()

        # Print received data for debugging
        print("Received data:", data)
        print("Type of data:", type(data))
        analyze = PeopleStrongDataAnalyzer()
        if "prompt" in data:
            prompt = data["prompt"]
            # Process the prompt using your query processor module (qp)
            response = analyze.predict(prompt)
            return str(response).strip("assistant:")
        else:
            return jsonify({"error": "Prompt not provided"}), 400
    except KeyError as ke:
        return jsonify({"error": f"Missing key in request: {str(ke)}"}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500
# this function is used to answer the query


@app.route("/visualize", methods=["POST"])
def visualise():
    try:
        data = request.get_json()

        # Print received data for debugging
        print("Received data:", data)
        print("Type of data:", type(data["prompt"]))
        visualize=Visualizer()
        if "prompt" in data:
            prompt = data["prompt"]
            print("hi this is the response step")
            prompting = f"""Visualize this data for me. This data was achieved from the query 
            {prompt}
            . Visualize it into a meaningful format so I can extract valuable insights from it."""
            chart=visualize.generate_visualization(prompting)
            chart[0][0].savefig("output.png")
            return send_file("./output.png", mimetype="image/png")
        else:
            return jsonify({"error": "Prompt not provided"}), 400
    except KeyError as ke:
        return jsonify({"error": f"Missing key in request: {str(ke)}"}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500
# this function is used to visualize the data


@app.route("/editVisualize", methods=["POST"])
def editVisualise():
    try:
        data = request.get_json()
        
        instructions = data["instructions"]
        prompt = data["prompt"]
        visualize = Visualizer()
        # chart=visualize.generate_visualization("Which employees have their wedding anniversary in august?")
        
        
        prompting = f"""Visualize this data for me. This data was achieved from the query 
        {prompt}
            . Visualize it into a meaningful format so I can extract valuable insights from it."""
        chart=visualize.generate_visualization(prompting)
        chart[0][0].savefig("output.png")
        visualize._load_charts("charts.pkl")
        edited = visualize.edit_visualization(ind=0, instructions=instructions)
        
        
        # Check if edited list is not empty before accessing its first element
        if edited:
            edited[0].savefig("output.png")
            return send_file("./output.png", mimetype="image/png")
        else:
            return jsonify({"error": "No visualization was generated"}), 400
        
    except KeyError as ke:
        return jsonify({"error": f"Missing key in request: {str(ke)}"}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(debug=True)
