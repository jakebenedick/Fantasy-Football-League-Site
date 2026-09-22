"use client";
/* eslint-disable @next/next/no-img-element -- Sleeper avatar thumbnails are already CDN-sized. */

import { FormEvent, useEffect, useState } from "react";
import { AppFooter } from "@/components/layout/AppFooter";
import { AppHeader } from "@/components/layout/AppHeader";
import {
  LeagueDashboard,
  type LeagueContext as Context,
} from "@/features/league-shell";
import {
  LeagueLoadingScreen,
  LeaguePicker,
  WelcomeScreen,
  clearSavedLeague,
  readSavedLeague,
  saveLeague,
  type League,
} from "@/features/onboarding";
import type { ScoringAudit } from "@/features/statistics";
import { useTheme } from "@/hooks";
import { getJson } from "@/services";

type Stage = "welcome" | "leagues" | "loading" | "dashboard";


export default function Home() {
  const [stage, setStage] = useState<Stage>("welcome");
  const [username, setUsername] = useState("");
  const [activeUsername, setActiveUsername] = useState("");
  const [season, setSeason] = useState(new Date().getFullYear());
  const [leagues, setLeagues] = useState<League[]>([]);
  const [context, setContext] = useState<Context | null>(null);
  const [preloadedStatistics, setPreloadedStatistics] =
    useState<ScoringAudit | null>(null);
  const [selectedLeague, setSelectedLeague] = useState<League | null>(null);
  const [loadingStep, setLoadingStep] = useState(1);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [rememberLeague, setRememberLeague] = useState(false);
  const [hasSavedLeague, setHasSavedLeague] = useState(false);
  const { theme, chooseTheme } = useTheme();

  async function findLeagues(event: FormEvent) {
    event.preventDefault();
    if (!username.trim()) return;
    setLoading(true);
    setError("");
    try {
      const name = username.trim();
      const result = await getJson<League[]>(
        `/api/v1/sleeper/users/${encodeURIComponent(
          name
        )}/leagues?season=${season}`
      );
      setActiveUsername(name);
      setLeagues(result);
      setStage("leagues");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unable to load leagues.");
    } finally {
      setLoading(false);
    }
  }

  async function loadLeague(
    league: League,
    lookupUsername: string,
    persistOnDevice: boolean
  ) {
    setSelectedLeague(league);
    setPreloadedStatistics(null);
    setStage("loading");
    setLoadingStep(1);
    setLoading(true);
    setError("");
    try {
      const nextContext = await getJson<Context>(
        `/api/v1/sleeper/users/${encodeURIComponent(lookupUsername)}/leagues/${
          league.league_id
        }`
      );
      setContext(nextContext);
      setLoadingStep(4);

      // Statistics are part of league setup, not a deferred enhancement. Keep
      // the setup screen active until the default view is ready so users never
      // have to wait through a second loading cycle after opening the dashboard.
      const defaultStatsSeason = Math.max(1999, Number(league.season) - 1);
      const nextStatistics = await getJson<ScoringAudit>(
        `/api/v1/sleeper/leagues/${league.league_id}/statistics?season=${defaultStatsSeason}`
      );
      setPreloadedStatistics(nextStatistics);
      // On PostgreSQL-backed deployments this imports each public nflverse
      // season once. Later player-card requests become indexed database reads.
      await getJson<{ database_configured: boolean; seasons: number[] }>(
        `/api/v1/sleeper/nfl-statistics/warm?start_season=2008&end_season=${defaultStatsSeason}`
      );
      setLoadingStep(5);
      setStage("dashboard");
      if (persistOnDevice) {
        saveLeague(lookupUsername, league.league_id, Number(league.season));
        setHasSavedLeague(true);
      } else {
        clearSavedLeague();
        setHasSavedLeague(false);
      }
    } catch (e) {
      setStage("leagues");
      setError(
        e instanceof Error ? e.message : "Unable to import this league."
      );
    } finally {
      setLoading(false);
    }
  }

  async function openLeague(league: League) {
    await loadLeague(league, activeUsername, rememberLeague);
  }

  useEffect(() => {
    const savedLeague = readSavedLeague();
    if (!savedLeague) return;
    const saved = savedLeague;

    setUsername(saved.username);
    setActiveUsername(saved.username);
    setSeason(saved.season);
    setRememberLeague(true);
    setHasSavedLeague(true);
    setLoading(true);

    async function restoreLeague() {
      try {
        const savedLeagues = await getJson<League[]>(
          `/api/v1/sleeper/users/${encodeURIComponent(
            saved.username
          )}/leagues?season=${saved.season}`
        );
        setLeagues(savedLeagues);
        const league = savedLeagues.find(
          (candidate) => candidate.league_id === saved.leagueId
        );
        if (!league) {
          setStage("welcome");
          setError(
            "Your saved league is no longer available for that season. Choose a league to continue."
          );
          setLoading(false);
          return;
        }
        await loadLeague(league, saved.username, true);
      } catch (reason) {
        setStage("welcome");
        setError(
          reason instanceof Error
            ? `We couldn't restore your saved league: ${reason.message}`
            : "We couldn't restore your saved league."
        );
        setLoading(false);
      }
    }

    void restoreLeague();
    // Restore is intentionally run once from the browser's saved preference.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function refresh() {
    if (context) await openLeague(context.league);
  }
  function reset() {
    setStage("welcome");
    setContext(null);
    setPreloadedStatistics(null);
    setSelectedLeague(null);
    setLeagues([]);
    setError("");
  }

  function forgetSavedLeague() {
    clearSavedLeague();
    setHasSavedLeague(false);
    setRememberLeague(false);
    reset();
    setUsername("");
    setActiveUsername("");
  }

  return (
    <div className="app-shell">
      <AppHeader
        theme={theme}
        activeUsername={activeUsername}
        selectedLeagueName={(context?.league ?? selectedLeague)?.name}
        showAccountContext={stage !== "welcome"}
        canSwitchLeague={leagues.length > 0}
        hasSavedLeague={hasSavedLeague}
        onThemeChange={chooseTheme}
        onReset={reset}
        onSwitchLeague={() => setStage("leagues")}
        onForgetSavedLeague={forgetSavedLeague}
      />
      <main className={`main ${stage === "welcome" ? "centered" : ""}`}>
        {stage === "welcome" && (
          <WelcomeScreen
            username={username}
            season={season}
            loading={loading}
            error={error}
            rememberLeague={rememberLeague}
            onUsernameChange={setUsername}
            onSeasonChange={setSeason}
            onRememberLeagueChange={setRememberLeague}
            onSubmit={findLeagues}
          />
        )}
        {stage === "leagues" && (
          <LeaguePicker
            username={activeUsername}
            season={season}
            leagues={leagues}
            loading={loading}
            error={error}
            onSelect={openLeague}
            onBack={reset}
          />
        )}
        {stage === "loading" && selectedLeague && (
          <LeagueLoadingScreen league={selectedLeague} activeStep={loadingStep} />
        )}
        {stage === "dashboard" && context && (
          <LeagueDashboard
            context={context}
            loading={loading}
            error={error}
            preloadedStatistics={preloadedStatistics}
            refresh={refresh}
            changeLeague={() => setStage("leagues")}
          />
        )}
      </main>
      <AppFooter />
    </div>
  );
}
