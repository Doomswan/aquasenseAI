import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import AquaSenseDashboard from "../AquaSenseAI_Dashboard_v2.jsx";

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <AquaSenseDashboard />
  </StrictMode>
);
