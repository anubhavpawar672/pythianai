from lida import llm
from lida import Manager, TextGenerationConfig
import os
from dotenv import load_dotenv
from typing import List
import pickle

load_dotenv()


class Visualizer:

    def __init__(self, model="gpt-4", temperature=0.5):
        openaiapi_key = os.getenv("OPENAI_API_KEY")
        self.lida = Manager(text_gen=llm("openai", api_key=openaiapi_key))
        self.textgen_config = TextGenerationConfig(
            n=1, temperature=temperature, model=model, use_cache=True
        )
        self.charts = []  # need charts as a global variable to edit it later on
        self.summary = None

    def _gen_summary_(self, csvfilepath):
        """Generates summary for the given data
        Args:
            csvfilepath (str, optional): Path to the csv file. Defaults to "output.csv".
        Returns:
            summary: Summary of the data"""
        summary = self.lida.summarize(
            csvfilepath, summary_method="default", textgen_config=self.textgen_config
        )
        self.summary = summary
        return summary

    def gen_goals(
        self,
        num_goals=2,
        summarize=True,
        csvfilepath="output.csv",
        temperature=0.1,
        prompt: str = None,
    ):
        """Generates Goals for the given data

        Args
        ---
            num_goals (int, optional): Number of goals to generate.
            csvfilepath (str, optional): Path to the csv file. Defaults to "output.csv".
            temperature (float, optional): Temperature for the model. Defaults to 0.1.
            prompt (str, optional): Prompt for the model if a persona is to be used. Defaults to None.
        Returns
        ---
            goals: List of goals
        """
        if summarize:
            summary = self._gen_summary_(csvfilepath)

        if prompt:
            persona = f"""A data scientist responsible to get useful insight from the data 
                         which was received from the sql query with the prompt: {prompt}"""
            goals = self.lida.goals(
                self.summary,
                n=num_goals,
                textgen_config=self.textgen_config,
                persona=persona,
            )
        else:
            goals = self.lida.goals(
                summary, n=num_goals, textgen_config=self.textgen_config
            )
        # each goal has question rationale and visualization
        return goals

    def generate_visualization(
        self, question, num_plots=1, library="seaborn", model="gpt-4"
    ):
        """Generates visualizations for the given question

        Args
        ---
            question (str): Question to be answered
            num_plots (int, optional): Number of plots to generate. Defaults to 1.
            library (str, optional): Library to use for visualization. Defaults to "seaborn".
            model (str, optional): Model to use for generating goals. Defaults to "gpt-4".
        Returns
        ---
            charts: List of charts"""

        self.textgen_config.model = model
        goals = self.gen_goals(num_goals=num_plots, prompt=question)

        for i in range(num_plots):
            chart = self.lida.visualize(
                summary=self.summary,
                goal=goals[i],
                textgen_config=self.textgen_config,
                library=library,
            )
            self.charts.append(chart)
        return self.charts

    def edit_visualization(self, instructions: List[str],ind=0):
        """Edit the visualization

        Args
        ----
            chart: Chart to be edited
            instructions: Instructions for editing the chart
        Returns
        ---
            chart: Edited chart"""
        print(self.charts[0][0].code)
        chart=self.charts[ind]
        chart = self.lida.edit(
            code=chart[0].code, summary=self.summary, instructions=instructions
        )
        # self.charts[index] = chart
        return chart
    
    def _save_charts(self, filename):
        with open(filename, "wb") as file:
            pickle.dump(self.charts, file)

    def _load_charts(self, filename):
        with open(filename, "rb") as file:
            self.charts = pickle.load(file)
        if not self.charts:
            raise ValueError("No charts found in the file.")

if __name__ == "__main__":
    visualize = Visualizer()
    chart=visualize.generate_visualization("Which employees have their wedding anniversary in august?"
    )
    visualize._load_charts("charts.pkl")
    edited = visualize.edit_visualization(ind=0, instructions=[ "Change the color of the plot to red","make line plot"])
        
        # Check if edited list is not empty before accessing its first element
    if edited:
        edited[0].savefig("output.png")
        # send_file("./output.png", mimetype="image/png")
