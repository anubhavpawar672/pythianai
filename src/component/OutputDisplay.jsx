import axios from "axios";

const handleSubmit = async ({ question }) => {
 // Set loading to true when submitting
  try {
    const response = await axios.post(
      "http://127.0.0.1:5000/answer",
      { prompt: question },
      {
        headers: {
          "Content-Type": "application/json",
        },
      }
    );
    return response.data; // Assuming your Flask app sends plain text
  } catch (error) {
    console.error("Error fetching data:", error);
  }
};

export default handleSubmit;

// const handleInputChange = (e) => {
//   setQuestion(e.target.value);
// };

// return (
//   <div>
//     <input
//       type="text"
//       value={question}
//       onChange={handleInputChange}
//       disabled={isLoading} // Disable input field while loading
//     />
//     <button onClick={handleSubmit} disabled={isLoading}>
//       {isLoading ? "Loading..." : "Submit"}
//     </button>

//     {/* Show loading indicator if isLoading is true */}
//     {isLoading && <p>Loading...</p>}

//     <h1>Output of Your Script:</h1>
//     <br />
//     <p>{output}</p>
//   </div>
// );
