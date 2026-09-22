import type { FormEvent } from "react";

export type WelcomeScreenProps = {
  username: string;
  season: number;
  loading: boolean;
  error: string;
  rememberLeague: boolean;
  onUsernameChange: (value: string) => void;
  onSeasonChange: (value: number) => void;
  onRememberLeagueChange: (value: boolean) => void;
  onSubmit: (event: FormEvent) => void;
};
