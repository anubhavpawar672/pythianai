import axios from "axios";
const handleVisual = async ({ question }) => {
  // Set loading to true when submitting
  try {
    const response = await axios.post(
      "http://127.0.0.1:5000/visualize",
      { prompt: question },
      {
        headers: {
          "Content-Type": "application/json",
        },
      }
    );
    // console.log("Visualization response:", response.data.visualization);
    return response.data; // Assuming your Flask app sends plain text;
  } catch (error) {
    console.error("Error fetching data:", error);
  }
};
export default handleVisual;
