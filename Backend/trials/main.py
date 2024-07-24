from flask import Flask, jsonify, request, send_file
import subprocess
from flask_cors import CORS
from chat import PeopleStrongDataAnalyzer
from lida import Manager, llm
from llama_index.agent.openai import OpenAIAssistantAgent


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


@app.route("/visualize", methods=["POST"])
def visualise():
    try:
        data = request.get_json()

        # Print received data for debugging
        print("Received data:", data)
        print("Type of data:", type(data["prompt"]))
        if "prompt" in data:
            prompt = data["prompt"]
            print("hi this is the response step")
            prompting = f"""Visualize this data for me. This data was achieved from the query 
            {prompt}
            . Visualize it into a meaningful format so I can extract valuable insights from it."""
            visualization(prompting).savefig("output.png")
            return send_file("./output.png", mimetype="image/png")
        else:
            return jsonify({"error": "Prompt not provided"}), 400
    except KeyError as ke:
        return jsonify({"error": f"Missing key in request: {str(ke)}"}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(debug=True)
