"""Read input data and write required exports without calculating results."""


def load_tournament_input(path):
    """Placeholder for loading tournament input from UTF-8 JSON."""
    raise NotImplementedError("Tournament input loading is not implemented yet.")


def export_match_results(
    matches, results_by_match, output_directory="outputs"
):
    """Placeholder for exporting match results as JSON."""
    raise NotImplementedError("Match-result export is not implemented yet.")


def export_standings_csv(standings, output_directory="outputs"):
    """Placeholder for exporting standings as CSV."""
    raise NotImplementedError("Standings export is not implemented yet.")


def export_schedule_csv(schedule, matches, output_directory="outputs"):
    """Placeholder for exporting schedule data as CSV."""
    raise NotImplementedError("Schedule export is not implemented yet.")


def export_elimination_stages(bracket, output_directory="outputs"):
    """Placeholder for exporting knockout stages as JSON."""
    raise NotImplementedError("Elimination-stage export is not implemented yet.")


def export_tournament_summary(
    champion_id, metrics, output_directory="outputs"
):
    """Placeholder for exporting a tournament summary as JSON."""
    raise NotImplementedError("Tournament-summary export is not implemented yet.")
