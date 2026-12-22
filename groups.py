
import random


def allocate_groups(participant_ids, number_of_groups=2):

    if number_of_groups <= 0:
        raise ValueError("Number of groups must be greater than zero.")

    if number_of_groups > len(participant_ids):
        raise ValueError("There cannot be more groups than participants.")

    if len(participant_ids) != len(set(participant_ids)):
        raise ValueError("Duplicate participant IDs are not allowed.")


    participant_ids = participant_ids.copy()

    random.seed(88)
    random.shuffle(participant_ids)

    groups = []

    for i in range(number_of_groups):
        group = {
            "group_id": f"G{i + 1}",
            "participant_ids": []
        }

        groups.append(group)

    for i, participant in enumerate(participant_ids):
        groups[i % number_of_groups]["participant_ids"].append(participant)

    return groups
