import React from "react";
import ReactDOM from "react-dom/client";
import { App } from "./App";
import "./terminal/terminal.css";
import "./terminal/motion.css";
import "./terminal/verified.css";
import "./terminal/mirror.css";
import "./terminal/theme.css";
import "./terminal/home.css";
import "./terminal/cc.css";
import "./terminal/alpha/alpha.css";
import { applyTheme, readThemePref, watchSystemTheme } from "./terminal/theme";
import { applyMotion, readMotion } from "./terminal/alpha/motionPref";

// The theme was already set before first paint by the inline script in index.html; this keeps it in sync
// with the stored choice and follows the device when the choice is "System".
applyTheme(readThemePref());
document.documentElement.setAttribute("data-skin", "alpha"); // the redesign's black and orange identity on every device
// One motion preference (Settings → Appearance → Motion), applied before first render so every page honours it.
applyMotion(readMotion());
watchSystemTheme();

// No service worker is registered at start-up. /sw.js is registered only when the user enables notifications
// (Settings), and it has no fetch handler: every view shows fresh PAPER data from the backend, never a cached copy.
ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
