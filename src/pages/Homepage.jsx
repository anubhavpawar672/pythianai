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

  const handleSend = async () => {
    if (humanMessage.trim()) {
      setShowMessages(true);
      setMessages((prevMessages) => [
        ...prevMessages,
        { type: "user", text: humanMessage },
        { type: "bot", text: "..." },
      ]);

      setHumanMessage("");

      const response = await handleSubmit({ question: humanMessage });

      setMessages((prevMessages) =>
        prevMessages.map((message, index) =>
          index === prevMessages.length - 1
            ? { ...message, text: response }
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
                    {/* Displaying messages */}
                    {messages.map((message, index) => (
                      <div
                        key={index}
                        className={`flex ${
                          message.type === "user"
                            ? "justify-end"
                            : "justify-start"
                        } mb-2`}
                      >
                        <div className="max-w-[50%]">
                          <div
                            className={`p-3 m-6 rounded-lg ${
                              message.type === "user"
                                ? "bg-blue-500 text-white"
                                : "bg-gray-200"
                            }`}
                          >
                            {message.text}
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
