import { Navigate, Route, Routes as RouterRoutes } from "react-router-dom";

import Layout from "./components/Layout";
import Assistant from "./pages/Assistant";
import Complaints from "./pages/Complaints";
import Dashboard from "./pages/Dashboard";
import Diversions from "./pages/Diversions";
import Feedback from "./pages/Feedback";
import Incidents from "./pages/Incidents";
import JourneyPlanner from "./pages/JourneyPlanner";
import RouteAnalytics from "./pages/RouteAnalytics";
import Routes from "./pages/Routes";
import Trips from "./pages/Trips";

export default function App() {
  return (
    <RouterRoutes>
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="planner" element={<JourneyPlanner />} />
        <Route path="assistant" element={<Assistant />} />
        <Route path="diversions" element={<Diversions />} />
        <Route path="incidents" element={<Incidents />} />
        <Route path="routes-analytics" element={<RouteAnalytics />} />
        <Route path="routes-analytics/:routeId" element={<RouteAnalytics />} />
        <Route path="complaints" element={<Complaints />} />
        {/* The old Advanced Analytics page folded into the Dashboard filters. */}
        <Route path="analytics" element={<Navigate to="/" replace />} />
        <Route path="submit" element={<Feedback />} />
        <Route path="routes" element={<Routes />} />
        <Route path="trips" element={<Trips />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </RouterRoutes>
  );
}
