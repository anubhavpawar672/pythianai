import React from "react";

const SideNav = () => {
  return (
    <div>
      <nav className="pl-5">
        <ul className="space-y-2">
          <li className="block bg-slate-200 rounded-md p-2 hover:scale-105 shadow-lg">
            Home
          </li>
          <li className="block bg-slate-200 rounded-md p-2 hover:scale-105 shadow-lg">
            About
          </li>
          <li className="block bg-slate-200 rounded-md p-2 hover:scale-105 shadow-lg">
            Contact
          </li>
        </ul>
      </nav>
    </div>
  );
};

export default SideNav;
