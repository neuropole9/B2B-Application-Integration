import {ClerkProvider} from '@clerk/react'
import {StrictMode,type ReactNode} from 'react'
import {createRoot} from 'react-dom/client'
import {BrowserRouter} from 'react-router-dom'
import {AuthProvider} from './app/AuthContext'
import App from './app/App'
import './styles.css'
import './product-media-upload.css'
import './ui-premium-refresh.css'
const publishableKey=import.meta.env.VITE_CLERK_PUBLISHABLE_KEY?.trim()
const application=<BrowserRouter><AuthProvider clerkEnabled={Boolean(publishableKey)}><App/></AuthProvider></BrowserRouter>
const authentication=(children:ReactNode)=>publishableKey?<ClerkProvider publishableKey={publishableKey} afterSignOutUrl="/login">{children}</ClerkProvider>:children
createRoot(document.getElementById('root')!).render(<StrictMode>{authentication(application)}</StrictMode>)
