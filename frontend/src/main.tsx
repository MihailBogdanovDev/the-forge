import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './styles/hud.css'
import App from './App.tsx'
import ModelGallery from './hud/ModelGallery.tsx'

const gallery = location.search.includes('gallery')

createRoot(document.getElementById('root')!).render(
  <StrictMode>{gallery ? <ModelGallery /> : <App />}</StrictMode>,
)
