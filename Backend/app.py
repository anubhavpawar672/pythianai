from flask import Flask, jsonify, request
import subprocess
from flask_cors import CORS

from sqlalchemy import (
    create_engine,
    MetaData,
    Table,
    Column,
    String,
    Integer,
    select,
)

engine = create_engine("sqlite:///ps.db")
metadata_obj = MetaData()

from llama_index.llms.openai import OpenAI

import openai
import os
from dotenv import load_dotenv
load_dotenv()
openai.api_key = os.getenv("OPENAI_API_KEY")

from IPython.display import Markdown, display
llm = OpenAI(temperature=0.1, model="gpt-3.5-turbo")


from llama_index.core.objects import (
    SQLTableNodeMapping,
    ObjectIndex,
    SQLTableSchema,
)

from llama_index.core import SQLDatabase, VectorStoreIndex
from llama_index.core import VectorStoreIndex
sql_database = SQLDatabase(engine)
table_node_mapping = SQLTableNodeMapping(sql_database)
table_schema_objs = [
     (SQLTableSchema(table_name="employee")),
     (SQLTableSchema(table_name="attendance")),
     (SQLTableSchema(table_name="learning")),
     (SQLTableSchema(table_name="performance"))
]  # add a SQLTableSchema for each table

obj_index = ObjectIndex.from_objects(
    table_schema_objs,
    table_node_mapping,
    VectorStoreIndex,
)
obj_retriever = obj_index.as_retriever(similarity_top_k=3)

from llama_index.core.retrievers import SQLRetriever
from typing import List
from llama_index.core.query_pipeline import FnComponent

sql_retriever = SQLRetriever(sql_database)


def get_table_context_str(table_schema_objs: List[SQLTableSchema]):
    """Get table context string."""
    context_strs = []
    for table_schema_obj in table_schema_objs:
        table_info = sql_database.get_single_table_info(
            table_schema_obj.table_name
        )
        if table_schema_obj.context_str:
            table_opt_context = " The table description is: "
            table_opt_context += table_schema_obj.context_str
            table_info += table_opt_context

        context_strs.append(table_info)
    return "\n\n".join(context_strs)


table_parser_component = FnComponent(fn=get_table_context_str)

import sqlite3 as sql
import csv

def export_to_csv(sql_query):
    conn=sql.connect('ps.db')
    cursor = conn.cursor()
    cursor.execute(str(sql_query))
    with open("output.csv", "w") as csv_file:
        csv_writer = csv.writer(csv_file, delimiter=",")
        print([i[0] for i in cursor.description])
        csv_writer.writerow([i[0] for i in cursor.description])
        csv_writer.writerows(cursor)

from llama_index.core.prompts.default_prompts import DEFAULT_TEXT_TO_SQL_PROMPT
from llama_index.core import PromptTemplate
from llama_index.core.query_pipeline import FnComponent
from llama_index.core.llms import ChatResponse


def parse_response_to_sql(response: ChatResponse) -> str:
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
    export_to_csv(response[:sql_result_start])
    if sql_result_start != -1:
        response = response[:sql_result_start]
    return response.strip().strip("```").strip()


sql_parser_component = FnComponent(fn=parse_response_to_sql)

text2sql_prompt = DEFAULT_TEXT_TO_SQL_PROMPT.partial_format(
    dialect=engine.dialect.name
)


from lida import Manager, llm
from llama_index.agent.openai import OpenAIAssistantAgent



def visualization(user):
    lida = Manager() # palm, cohere ..
    summary = lida.summarize("./output.csv")
    goals = lida.goals(summary, n=5) # generate goals

    agent = OpenAIAssistantAgent.from_new(
        name="Goal decider",
        instructions="""I already have the data. You just need to choose the goal whose visualization would ideally be the best way to depict 
        the answer to the question and then give only the corresponding index number. Do not modify the goals. Just give me an index number
        of whichever goal is the closest. Dont say anything else just give me a serial number as output.""",
        instructions_prefix = f"You have the following options for choosing as a goal: \n{goals}",
    )

    index = agent.chat(f"This is the question: {user}. You have to to give an index number of the goal which is simply better than others. the output format: a single integer and nothing else.")

    charts = lida.visualize(summary=summary, goal=goals[int(str(index))], library = 'seaborn')
    instructions = ["dont let labels overlap and make the entire graph have dimensions 300 by 300"]
    charts = lida.edit(code = charts[0].code, summary=summary, instructions=instructions)
    
    return charts[0]


response_synthesis_prompt_str = (
    "Given an input question, synthesize a response from the query results.\n"
    "Query: {query_str}\n"
    "SQL: {sql_query}\n"
    "SQL Response: {context_str}\n"
    "Response: "
)
response_synthesis_prompt = PromptTemplate(
    response_synthesis_prompt_str,
)

llm = OpenAI(model="gpt-3.5-turbo")

from llama_index.core.query_pipeline import (
    QueryPipeline as QP,
    Link,
    InputComponent,
    CustomQueryComponent,
)

qp = QP(
    modules={
        "input": InputComponent(),
        "table_retriever": obj_retriever,
        "table_output_parser": table_parser_component,
        "text2sql_prompt": text2sql_prompt,
        "text2sql_llm": llm,
        "sql_output_parser": sql_parser_component,
        "sql_retriever": sql_retriever,
        "response_synthesis_prompt": response_synthesis_prompt,
        "response_synthesis_llm": llm,
    },
    verbose=False,
)

qp.add_chain(["input", "table_retriever", "table_output_parser"])
qp.add_link("input", "text2sql_prompt", dest_key="query_str")
qp.add_link("table_output_parser", "text2sql_prompt", dest_key="schema")
qp.add_chain(
    ["text2sql_prompt", "text2sql_llm", "sql_output_parser", "sql_retriever"]
)
qp.add_link(
    "sql_output_parser", "response_synthesis_prompt", dest_key="sql_query"
)
qp.add_link(
    "sql_retriever", "response_synthesis_prompt", dest_key="context_str"
)
qp.add_link("input", "response_synthesis_prompt", dest_key="query_str")
qp.add_link("response_synthesis_prompt", "response_synthesis_llm")


# response = qp.run(
# query=f"all the tables have common employee_id you can use this as forigen keys for accessing other tables and the answer the query given as , {user}"
# )
# print(str(response))
# visualization(user)

app = Flask(__name__)
CORS(app)
@app.route('/', methods=['POST'])
def index():
    try:
        data = request.get_json()
        
        # Print received data for debugging
        print("Received data:", data)
        print("Type of data:", type(data))
        
        if 'prompt' in data:
            prompt = data['prompt']
            # Process the prompt using your query processor module (qp)
            response = qp.run(
                query=f"all the tables have common employee_id you can use this as foreign keys for accessing other tables and the answer the query which is given as, {prompt}. Note that when generating the answer present it neatly and if required in points."
            )
            return str(response).strip("assistant:")
        else:
            return jsonify({'error': 'Prompt not provided'}), 400
    except KeyError as ke:
        return jsonify({'error': f'Missing key in request: {str(ke)}'}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True)