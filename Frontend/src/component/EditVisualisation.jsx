import axios from "axios";
const handleRegenerate = async ({ question, instructions }) => {
  // Set loading to true when submitting
  try {
    const response = await axios.post(
      "http://127.0.0.1:5000/editVisualize",
      { prompt: question, instructions: instructions },

      {
        headers: {
          "Content-Type": "application/json",
        },
        responseType: "blob",
      }
    );
    // console.log("Visualization response:", response.data.visualization);
    const imageURL = URL.createObjectURL(response.data);
    console.log(response.data);
    return imageURL; // Assuming your Flask app sends plain text;
  } catch (error) {
    console.error("Error fetching data:", error);
  }
};
export default handleRegenerate;
