import React from "react";
import ReactDOM from "react-dom/client";

// Fira Sans weights: 400, 500, 600
import "@fontsource/fira-sans/400.css";
import "@fontsource/fira-sans/500.css";
import "@fontsource/fira-sans/600.css";
// Fira Code weights: 400, 500
import "@fontsource/fira-code/400.css";
import "@fontsource/fira-code/500.css";

import "./theme/tokens.css";
import { ThemeProvider } from "./theme/ThemeProvider";
import App from "./App";

ReactDOM.createRoot(document.getElementById("root") as HTMLElement).render(
  <React.StrictMode>
    <ThemeProvider>
      <App />
    </ThemeProvider>
  </React.StrictMode>
);
