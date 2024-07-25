from flask import Flask, jsonify, request, send_file
from flask_cors import CORS

from chat import PeopleStrongDataAnalyzer
from visualize import Visualizer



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
        visualize=Visualizer()
        if "prompt" in data:
            prompt = data["prompt"]
            print("hi this is the response step")
            prompting = f"""Visualize this data for me. This data was achieved from the query 
            {prompt}
            . Visualize it into a meaningful format so I can extract valuable insights from it."""
            chart=visualize.generate_visualization(prompt)
            chart[0][0].savefig("output.png")
            return send_file("./output.png", mimetype="image/png")
        else:
            return jsonify({"error": "Prompt not provided"}), 400
    except KeyError as ke:
        return jsonify({"error": f"Missing key in request: {str(ke)}"}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(debug=True)
