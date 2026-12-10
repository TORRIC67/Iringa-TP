import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import "leaflet/dist/leaflet.css";
import "./styles.css";
import App from "./App.jsx";
import { AuthProvider } from "./auth.jsx";
import { BrandProvider } from "./brand.jsx";
import "./cx/pwa.js"; // starts listening for the "install app" offer as early as possible

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <BrandProvider>
      <BrowserRouter>
        <AuthProvider>
          <App />
        </AuthProvider>
      </BrowserRouter>
    </BrandProvider>
  </React.StrictMode>
);

// The service worker makes the site installable and shows a friendly page when offline (see public/sw.js).
// Only in the built site: in development it would cache files you are still editing.
if ("serviceWorker" in navigator && import.meta.env.PROD) {
  window.addEventListener("load", () => navigator.serviceWorker.register("/sw.js").catch(() => { /* not fatal */ }));
}
