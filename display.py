"""Present tournament data without implementing tournament business logic."""


def show_groups(groups, participants):
    """Display group and participant information."""
    print("\n--- Groups ---")

    if not groups:
        print("No groups available.")
    else:
        for group in groups:
            print(group)

    print("\n--- Participants ---")

    if not participants:
        print("No participants available.")
    else:
        for participant in participants:
            print(participant)


def show_fixtures(matches, schedule):
    """Display matches and their schedule status."""
    print("\n--- Fixtures ---")

    if not matches:
        print("No matches available.")
    else:
        for match in matches:
            print(match)

    print("\n--- Schedule ---")

    if not schedule:
        print("No schedule available.")
    else:
        for item in schedule:
            print(item)


def show_standings(standings):
    """Display tournament standings."""
    print("\n--- Standings ---")

    if not standings:
        print("No standings available.")
    else:
        for team in standings:
            print(team)


def show_bracket(bracket):
    """Display knockout bracket information."""
    print("\n--- Knockout Bracket ---")

    if not bracket:
        print("No bracket available.")
    else:
        for match in bracket:
            print(match)


def show_error(message):
    """Display an error message."""
    print("Error:", message)
