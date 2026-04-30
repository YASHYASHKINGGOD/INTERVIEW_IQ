import { HashRouter, Routes, Route, Navigate } from 'react-router-dom'
import Home from './screens/Home'
import NewInterview from './screens/NewInterview'
import Recording from './screens/Recording'
import Processing from './screens/Processing'
import Report from './screens/Report'
import History from './screens/History'
import Progress from './screens/Progress'
import Profile from './screens/Profile'

export default function App() {
  return (
    <HashRouter>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/new" element={<NewInterview />} />
        <Route path="/recording" element={<Recording />} />
        <Route path="/processing/:sessionId" element={<Processing />} />
        <Route path="/report/:sessionId" element={<Report />} />
        <Route path="/history" element={<History />} />
        <Route path="/progress" element={<Progress />} />
        <Route path="/profile" element={<Profile />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </HashRouter>
  )
}
