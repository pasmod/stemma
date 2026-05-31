import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import './styles/global.css'
import App from './App'

// vite.config.js sets `base` for production; in dev it is '/'.
// import.meta.env.BASE_URL ends with a slash — strip it for react-router's basename.
const rawBase = import.meta.env.BASE_URL || '/';
const basename = rawBase === '/' || rawBase === './' ? '/' : rawBase.replace(/\/$/, '');

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <BrowserRouter basename={basename}>
      <App />
    </BrowserRouter>
  </React.StrictMode>
)
