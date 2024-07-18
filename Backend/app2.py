import pandas as pd
from pathlib import Path
import os
from flask import Flask, jsonify, request ,send_file
import subprocess
from flask_cors import CORS
import matplotlib
matplotlib.use('Agg')

data_dir = Path("./full_dumps/data/")
csv_files = sorted([f for f in data_dir.glob("*.csv")])
dfs = []
for csv_file in csv_files:
    print(f"processing file: {csv_file}")
    try:
        df = pd.read_csv(csv_file)
        dfs.append(df)
    except Exception as e:
        print(f"Error parsing {csv_file}: {str(e)}")
        
tableinfo_dir = "PeopleStrong_TableInfo"
os.makedirs(tableinfo_dir, exist_ok=True)

from llama_index.core.program import LLMTextCompletionProgram
from llama_index.core.bridge.pydantic import BaseModel, Field
from llama_index.llms.openai import OpenAI


class TableInfo(BaseModel):
    """Information regarding a structured table."""

    table_name: str = Field(
        ..., description="table name (must be underscores and NO spaces)"
    )
    table_summary: str = Field(
        ..., description="short, concise summary/caption of the table"
    )


prompt_str = """\
Give me a summary of the table with the following JSON format.

- The table name must be unique to the table and describe it while being concise. 
- Do NOT output a generic table name (e.g. table, my_table).

Do NOT make the table name one of the following: {exclude_table_name_list}

Table:
{table_str}

Summary: """

program = LLMTextCompletionProgram.from_defaults(
    output_cls=TableInfo,
    llm=OpenAI(model="gpt-4o", temperature=0),
    prompt_template_str=prompt_str,
)

import json


def _get_tableinfo_with_index(idx: int) -> str:
    results_gen = Path(tableinfo_dir).glob(f"{idx}_*")
    results_list = list(results_gen)
    if len(results_list) == 0:
        return None
    elif len(results_list) == 1:
        path = results_list[0]
        return TableInfo.parse_file(path)
    else:
        raise ValueError(
            f"More than one file matching index: {list(results_gen)}"
        )


table_names = set()
table_infos = []
for idx, df in enumerate(dfs):
    table_info = _get_tableinfo_with_index(idx)
    if table_info:
        table_infos.append(table_info)
    else:
        while True:
            df_str = df.sample(20).to_csv()
            table_info = program(
                table_str=df_str,
                exclude_table_name_list=str(list(table_names)),
            )
            table_name = table_info.table_name
            print(f"Processed table: {table_name}")
            if table_name not in table_names:
                table_names.add(table_name)
                break
            else:
                # try again
                print(f"Table name {table_name} already exists, trying again.")
                pass

        out_file = f"{tableinfo_dir}/{idx}_{table_name}.json"
        json.dump(table_info.dict(), open(out_file, "w"))
    table_infos.append(table_info)
   

import json
import pandas as pd
from pathlib import Path
from llama_index.core.bridge.pydantic import BaseModel, Field
from llama_index.llms.openai import OpenAI

tableinfo_dir = "PeopleStrong_TableInfo"

class TableInfo(BaseModel):
    """Information regarding a structured table."""

    table_name: str = Field(
        ..., description="table name (must be underscores and NO spaces)"
    )
    table_summary: str = Field(
        ..., description="short, concise summary/caption of the table"
    )
    
def _get_tableinfo_with_index(idx: int) -> str:
    results_gen = Path(tableinfo_dir).glob(f"{idx}_*")
    results_list = list(results_gen)
    if len(results_list) == 0:
        return None
    elif len(results_list) == 1:
        path = results_list[0]
        return TableInfo.parse_file(path)
    else:
        raise ValueError(
            f"More than one file matching index: {list(results_gen)}"
        )

# Initialize an empty list to store table information
table_infos = []

for idx in range(4):
    table_info = _get_tableinfo_with_index(idx)
    if table_info is not None:
        table_infos.append(table_info)

# Verify the contents of table_infos
print(table_infos)

# put data into sqlite db
from sqlalchemy import (
    create_engine,
    MetaData,
    Table,
    Column,
    String,
    Integer,
)
import re


# Function to create a sanitized column name
def sanitize_column_name(col_name):
    # Remove special characters and replace spaces with underscores
    return re.sub(r"\W+", "_", col_name)


# Function to create a table from a DataFrame using SQLAlchemy
def create_table_from_dataframe(
    df: pd.DataFrame, table_name: str, engine, metadata_obj
):
    # Sanitize column names
    sanitized_columns = {col: sanitize_column_name(col) for col in df.columns}
    df = df.rename(columns=sanitized_columns)

    # Dynamically create columns based on DataFrame columns and data types
    columns = [
        Column(col, String if dtype == "object" else Integer)
        for col, dtype in zip(df.columns, df.dtypes)
    ]

    # Create a table with the defined columns
    table = Table(table_name, metadata_obj, *columns)

    # Create the table in the database
    metadata_obj.create_all(engine)

    # Insert data from DataFrame into the table
    with engine.connect() as conn:
        for _, row in df.iterrows():
            insert_stmt = table.insert().values(**row.to_dict())
            conn.execute(insert_stmt)
        conn.commit()


engine = create_engine("sqlite:///psdb")
metadata_obj = MetaData()
# for idx, df in enumerate(dfs):
#     tableinfo = _get_tableinfo_with_index(idx)
#     print(f"Creating table: {tableinfo.table_name}")
#     create_table_from_dataframe(df, tableinfo.table_name, engine, metadata_obj)
    
import nest_asyncio

nest_asyncio.apply()


import os
'''
os.environ["GROQ_API_KEY"] = os.getenv("GROQ_API_KEY")
os.environ["OPENAI_API_KEY"] = os.getenv("OPENAI_API_KEY")'''
from dotenv import load_dotenv
load_dotenv()


from llama_index.core.objects import (
    SQLTableNodeMapping,
    ObjectIndex,
    SQLTableSchema,
)
from llama_index.core import SQLDatabase, VectorStoreIndex
from sqlalchemy import create_engine, MetaData

engine = create_engine("sqlite:///psdb")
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

# import sqlite3 as sql
# import csv

# def export_to_csv(sql_query):
#     conn=sql.connect('ps.db')
#     cursor = conn.cursor()
#     cursor.execute(str(sql_query))
#     with open("output.csv", "w") as csv_file:
#         csv_writer = csv.writer(csv_file, delimiter=",")
#         print([i[0] for i in cursor.description])
#         csv_writer.writerow([i[0] for i in cursor.description])
#         csv_writer.writerows(cursor)

from llama_index.core.prompts.default_prompts import DEFAULT_TEXT_TO_SQL_PROMPT
from llama_index.core import PromptTemplate
from llama_index.core.query_pipeline import FnComponent
from llama_index.core.llms import ChatResponse


def parse_response_to_sql(response: ChatResponse) -> str:
    """Parse response to SQL."""
    response = response.message.content
    print(response)
    sql_query_start = response.find("SQLQuery:")
    # export_to_csv(response[:sql_result_start])
    if sql_query_start != -1:
        response = response[sql_query_start:]
        # TODO: move to removeprefix after Python 3.9+
        if response.startswith("SQLQuery:"):
            response = response[len("SQLQuery:") :]
    sql_result_start = response.find("SQLResult:")
    if sql_result_start != -1:
        response = response[:sql_result_start]
    return response.strip().strip("```sql").strip()


sql_parser_component = FnComponent(fn=parse_response_to_sql)

text2sql_prompt = DEFAULT_TEXT_TO_SQL_PROMPT.partial_format(
    dialect=engine.dialect.name
)

# def visualization(user):
#     lida = Manager() # palm, cohere ..
#     summary = lida.summarize("./output.csv")
#     goals = lida.goals(summary, n=5) # generate goals

#     agent = OpenAIAssistantAgent.from_new(
#         name="Goal decider",
#         instructions="""I already have the data. You just need to choose the goal whose visualization would ideally be the best way to depict 
#         the answer to the question and then give only the corresponding index number. Do not modify the goals. Just give me an index number
#         of whichever goal is the closest. Dont say anything else just give me a serial number as output.""",
#         instructions_prefix = f"You have the following options for choosing as a goal: \n{goals}",
#     )

#     index = agent.chat(f"This is the question: {user}. You have to to give an index number of the goal which is simply better than others. the output format: a single integer and nothing else.")

#     charts = lida.visualize(summary=summary, goal=goals[int(str(index))], library = 'seaborn')
#     instructions = ["dont let labels overlap and make the entire graph have dimensions 300 by 300"]
#     charts = lida.edit(code = charts[0].code, summary=summary, instructions=instructions)
    
#     return charts[0]
# print(text2sql_prompt.template)

# Response synthesis response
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
llm = OpenAI(model="gpt-4o")

# Define QP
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
    verbose=True,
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


query_preamble = (
    "All employees are uniquely identified by the field `employee_id` which exists in all tables except `courses_description`.\n"
    "They belong to different departments which is available in the field `department` given in the `employee_data_summary` table. \n"
    "They also perform different duties as mentioned in the field `job_role` in the same table.\n"
    "Most SQL join queries can be done using the `employee_id` field. For queries pertaining to employees by name, find out their `employee_id` and then use this id to filter any other table as required.\n"
    "Also, all courses are identified by the field `course_id` or `courseid`. Use the `courses_description` table only if you want to recommend courses. While recommending courses, you can follow the following logic:\n"
    " - Find out the department that the employee is in. Then look for the courses being done by other employees from the same department and recommend those courses. \n"
    " - Look at the `courseTag` for the courses already done by the employee. Then recommend other courses which have the same tag.\n"
     "Any of these approaches will be useful while recommending courses and you MUST execute all the queries and provide the actual course names that the employee should do. Do not give example course names. You MUST execute the query and then return the results as the recommended course names.\n"
    "Performance of employees or departments should be assesed based on the `performance_score` in the `employee_performance_reviews` table. Employees can ofcourse be linked to departments too based on their employee_id and the department they work under.\n "
    "Based on this information, please answer this query: "
)


app = Flask(__name__)
CORS(app)

@app.route('/answer', methods=['POST'])
def index():
    try:
        data = request.get_json()
        
        # Print received data for debugging
        print("Received data:", data)
        print("Type of data:", type(data))
        
        if 'prompt' in data:
            prompt = data['prompt']
            # Process the prompt using your query processor module (qp)
            response = qp.run(query=f"{query_preamble}{prompt}")
            return str(response).strip("assistant:")
        else:
            return jsonify({'error': 'Prompt not provided'}), 400
    except KeyError as ke:
        return jsonify({'error': f'Missing key in request: {str(ke)}'}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    
@app.route('/visualize', methods=['POST'])

def visualise():
    try:
        data = request.get_json()
        
        # Print received data for debugging
        print("Received data:", data)
        print("Type of data:", type(data))
        
        if 'prompt' in data:
            prompt = data['prompt']
            visualization(prompt).savefig('output.png')
            return send_file('./output.png', mimetype='image/png')
        else:
            return jsonify({'error': 'Prompt not provided'}), 400
    except KeyError as ke:
        return jsonify({'error': f'Missing key in request: {str(ke)}'}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500




if __name__ == '__main__':
    app.run(debug=True)