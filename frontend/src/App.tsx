import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/layout/AppShell";
import { ProtectedRoute } from "./components/layout/ProtectedRoute";
import { CheckinScreen } from "./screens/CheckinScreen";
import { ConsentScreen } from "./screens/ConsentScreen";
import { DashboardScreen } from "./screens/DashboardScreen";
import { HomeScreen } from "./screens/HomeScreen";
import { PlayerScreen } from "./screens/PlayerScreen";
import { PostCheckinScreen } from "./screens/PostCheckinScreen";
import { ResultScreen } from "./screens/ResultScreen";
import { SettingsScreen } from "./screens/SettingsScreen";
import { SummaryScreen } from "./screens/SummaryScreen";
import { SupportScreen } from "./screens/SupportScreen";
import { WelcomeScreen } from "./screens/WelcomeScreen";
import { InterventionProvider } from "./state/InterventionContext";
import { SessionProvider } from "./state/SessionContext";

export function AppRoutes() {
  return (
    <AppShell>
      <Routes>
        <Route path="/welcome" element={<WelcomeScreen />} />
        <Route path="/consent" element={<ConsentScreen />} />
        <Route
          path="/"
          element={
            <ProtectedRoute>
              <HomeScreen />
            </ProtectedRoute>
          }
        />
        <Route
          path="/checkin"
          element={
            <ProtectedRoute>
              <CheckinScreen />
            </ProtectedRoute>
          }
        />
        <Route
          path="/result"
          element={
            <ProtectedRoute>
              <ResultScreen />
            </ProtectedRoute>
          }
        />
        <Route
          path="/player"
          element={
            <ProtectedRoute>
              <PlayerScreen />
            </ProtectedRoute>
          }
        />
        <Route
          path="/post-checkin"
          element={
            <ProtectedRoute>
              <PostCheckinScreen />
            </ProtectedRoute>
          }
        />
        <Route
          path="/summary"
          element={
            <ProtectedRoute>
              <SummaryScreen />
            </ProtectedRoute>
          }
        />
        <Route
          path="/dashboard"
          element={
            <ProtectedRoute>
              <DashboardScreen />
            </ProtectedRoute>
          }
        />
        <Route
          path="/settings"
          element={
            <ProtectedRoute>
              <SettingsScreen />
            </ProtectedRoute>
          }
        />
        <Route path="/support" element={<SupportScreen />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppShell>
  );
}

export function App() {
  return (
    <SessionProvider>
      <InterventionProvider>
        <BrowserRouter>
          <AppRoutes />
        </BrowserRouter>
      </InterventionProvider>
    </SessionProvider>
  );
}

export default App;
