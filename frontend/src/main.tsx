import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import { Login, Dashboard, Explorer, TransactionDetails, InvestigationWorkspace, History, Report, Profile } from './pages'
import './styles.css'

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/" element={<Dashboard />} />
        <Route path="/transactions" element={<Explorer />} />
        <Route path="/transactions/:txnId" element={<TransactionDetails />} />
        <Route path="/investigations" element={<History />} />
        <Route path="/investigations/new/:txnId" element={<InvestigationWorkspace />} />
        <Route path="/investigations/:id/report" element={<Report />} />
        <Route path="/profile" element={<Profile />} />
      </Routes>
    </BrowserRouter>
  </React.StrictMode>
)