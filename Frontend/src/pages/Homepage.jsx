import React, { useState, useEffect, useRef } from "react";
import Navbar from "../component/Navbar";
import TextField from "@mui/material/TextField";
import IconButton from "@mui/material/IconButton";
import SendIcon from "@mui/icons-material/Send";
import AttachFileIcon from "@mui/icons-material/AttachFile";
import { gsap } from "gsap";
import { useGSAP } from "@gsap/react";
import { TextPlugin } from "gsap/TextPlugin";
import SideNav from "../component/SideNav";
import handleSubmit from "../component/OutputDisplay";
import handleVisual from "../component/VisualiseDisplay";
import AddCircleOutlineOutlinedIcon from "@mui/icons-material/AddCircleOutlineOutlined";
import DeleteIcon from "@mui/icons-material/Delete";
import handleRegenerate from "../component/EditVisualisation";
const Homepage = () => {
  useGSAP(() => {
    gsap.registerPlugin(TextPlugin);
    const t1 = gsap.timeline();
    t1.to(".font-quote", {
      duration: 1,
      text: "Empowering you",
    })
      .to(".font-quote", {
        duration: 0,
        text: "",
      })
      .to(".font-quote", {
        duration: 1,
        text: "to make a difference",
      })
      .to(".font-quote", {
        duration: 0,
        text: "",
      })
      .to(".font-quote", {
        duration: 1,
        text: "PeopleStrong",
      });
  });

  const [messages, setMessages] = useState([]);
  const [humanMessage, setHumanMessage] = useState("");
  const messagesEndRef = useRef(null);
  const [showMessages, setShowMessages] = useState(false);
  const [visualizedMessageIndex, setVisualizedMessageIndex] = useState(null);
  const [inputs, setInputs] = useState([""]);

  const handleAddInput = () => {
    setInputs([...inputs, ""]);
  };

  const handleInputChange = (index, event) => {
    console.log(inputs);
    const newInputs = [...inputs];
    newInputs[index] = event.target.value;
    setInputs(newInputs);
  };

  const handleDeleteInput = (index) => {
    const newInputs = inputs.filter((_, i) => i !== index);
    setInputs(newInputs);
  };

  const handleModifications = async (index) => {
    try {
      const response = await handleRegenerate({
        question: messages[index].humanMsg,
        instructions: inputs,
      });

      setMessages((prevMessages) =>
        prevMessages.map((message, i) =>
          i === index ? { ...message, visualization: response } : message
        )
      );
      setInputs([""]);
    } catch (error) {
      console.error("Error regenerating visualization data:", error);
    }
  };

  const handleVisualiseClick = async (index) => {
    if (index === visualizedMessageIndex) {
      // Toggle off the visualization
      setVisualizedMessageIndex(null);
      return;
    }

    try {
      if (messages[index].visualization) {
        // If visualization data already exists, toggle on
        setVisualizedMessageIndex(index);
      } else {
        // Otherwise fetch visualization data
        const visualizationData = await handleVisual({
          question: messages[index].humanMsg,
        });

        setMessages((prevMessages) =>
          prevMessages.map((message, i) =>
            i === index
              ? { ...message, visualization: visualizationData }
              : message
          )
        );

        setVisualizedMessageIndex(index);
      }
    } catch (error) {
      console.error("Error fetching visualization data:", error);
    }
  };

  const renderVisualization = (visualization) => {
    if (!visualization) {
      return null;
    }
    return (
      <div className="my-2 visualization">
        <img src={visualization} alt="Visualization" />
      </div>
    );
  };

  const handleSend = async () => {
    if (humanMessage.trim()) {
      setShowMessages(true);
      setMessages((prevMessages) => [
        ...prevMessages,
        { humanMsg: humanMessage, botMsg: "...", visualization: null },
      ]);
      setHumanMessage("");
      const response = await handleSubmit({ question: humanMessage });
      setMessages((prevMessages) =>
        prevMessages.map((message, i) =>
          i === prevMessages.length - 1
            ? { ...message, botMsg: response }
            : message
        )
      );
    }
  };

  useEffect(() => {
    if (messagesEndRef.current) {
      messagesEndRef.current.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages]);

  return (
    <div
      className="h-screen relative bg-cover bg-center"
      style={{
        backgroundImage:
          "url('https://images.pexels.com/photos/1103970/pexels-photo-1103970.jpeg?auto=compress&cs=tinysrgb&w=600')",
      }}
    >
      <Navbar />
      <div className="flex relative">
        <aside className="w-[200px] mt-10 h-full">
          <SideNav />
        </aside>
        <main className="flex-1 mt-10 px-10">
          <div className="bg-white h-[580px] rounded-md opacity-80 relative">
            <div className="flex flex-col h-full">
              {showMessages ? (
                <div className="flex flex-col h-full">
                  <div className="overflow-y-auto p-6 mb-28 flex flex-col">
                    {messages.map((message, index) => (
                      <div key={index} className="mb-2">
                        <div className="flex justify-end mb-2">
                          <div className="max-w-[50%] min-w-[20%] bg-blue-500 text-white p-3 m-6 rounded-lg relative">
                            {message.humanMsg}
                          </div>
                        </div>
                        <div className="flex justify-start mb-2">
                          <div className="max-w-[50%] min-w-[20%] bg-gray-200 p-3 m-6 rounded-lg relative">
                            {message.botMsg}
                            {/* if message.notMsg is more that 400 words add a readmore clickable to open the rest of the  */}
                            {message.botMsg !== "..." && (
                              <>
                                <div className="mt-3 flex justify-end">
                                  <button
                                    className="bg-blue-500 text-white p-2 rounded-lg hover:bg-blue-600"
                                    onClick={() => handleVisualiseClick(index)}
                                  >
                                    Visualise
                                  </button>
                                </div>
                                {visualizedMessageIndex === index && (
                                  <>
                                    {renderVisualization(message.visualization)}
                                    <div className="px-6 py-3  rounded-lg ">
                                      <h3 className="font-semibold text-lg text-gray-800 mb-4">
                                        Make changes in the graph
                                      </h3>
                                      {inputs.map((input, inputIndex) => (
                                        <div
                                          key={inputIndex}
                                          className="flex items-center space-x-3 mb-3"
                                        >
                                          <input
                                            type="text"
                                            placeholder={`For example: Make a line plot ${
                                              inputIndex + 1
                                            }`}
                                            value={input}
                                            onChange={(event) =>
                                              handleInputChange(
                                                inputIndex,
                                                event
                                              )
                                            }
                                            className="w-full border border-gray-300 rounded-md px-4 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
                                          />
                                          <button
                                            className="flex items-center justify-center w-8 h-8 bg-black text-white rounded-full hover:bg-red-600 focus:outline-none focus:ring-2 focus:ring-red-500"
                                            onClick={() =>
                                              handleDeleteInput(inputIndex)
                                            }
                                          >
                                            <DeleteIcon />
                                          </button>
                                        </div>
                                      ))}
                                      <div className="flex justify-end">
                                        <button
                                          className="bg-blue-500 text-white p-2 rounded-lg hover:bg-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-500 mx-5"
                                          onClick={handleAddInput}
                                        >
                                          Add more
                                        </button>
                                        <button
                                          className="bg-blue-500 text-white p-2 rounded-lg hover:bg-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-500"
                                          onClick={() =>
                                            handleModifications(index)
                                          }
                                        >
                                          Regenerate
                                        </button>
                                      </div>
                                    </div>
                                  </>
                                )}
                              </>
                            )}
                          </div>
                        </div>
                      </div>
                    ))}
                    <div ref={messagesEndRef} />
                  </div>
                </div>
              ) : (
                <div className="flex absolute inset-0 items-center justify-center">
                  <div className="text-blue-900 p-2 rounded-lg flex items-center justify-center font-bold text-xl">
                    <p className="font-quote"></p>
                  </div>
                </div>
              )}
              <div className="p-6 flex items-center absolute bottom-2 w-full">
                <TextField
                  variant="outlined"
                  fullWidth
                  value={humanMessage}
                  onChange={(e) => setHumanMessage(e.target.value)}
                  placeholder="Type your message..."
                />
                <div className="flex gap-2">
                  <IconButton color="primary" onClick={handleSend}>
                    <SendIcon />
                  </IconButton>
                  <IconButton color="primary">
                    <AttachFileIcon />
                  </IconButton>
                </div>
              </div>
            </div>
          </div>
        </main>
      </div>
    </div>
  );
};

export default Homepage;
