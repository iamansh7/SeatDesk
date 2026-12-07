
def merge_sorted(a, b, key=lambda x: x):
    """Merge two sorted lists. Equal keys from a come first."""
    result = []
    i = 0
    j = 0

    while i < len(a) and j < len(b):
        if key(a[i]) <= key(b[j]):
            result.append(a[i])
            i += 1
        else:
            result.append(b[j])
            j += 1

    result.extend(a[i:])
    result.extend(b[j:])

    return result


def second_highest_fare(fares):
    """Return the second-largest distinct fare, or None."""
    highest = None
    second_highest = None

    for fare in fares:
        if highest is None or fare > highest:
            second_highest = highest
            highest = fare
        elif fare != highest and (
            second_highest is None or fare > second_highest
        ):
            second_highest = fare

    return second_highest


def duplicate_bookings(bookings):
    """Return sorted passenger-trip pairs that occur more than once."""
    counts = {}

    for booking in bookings:
        pair = (booking["passenger_id"], booking["trip_id"])
        counts[pair] = counts.get(pair, 0) + 1

    duplicates = [
        pair for pair, count in counts.items()
        if count > 1
    ]

    return sorted(duplicates)


def pairs_for_budget_nested(fares, budget):
    """Find matching index pairs using two nested loops."""
    pairs = []
    comparisons = 0

    for i in range(len(fares)):
        for j in range(i + 1, len(fares)):
            comparisons += 1

            if fares[i] + fares[j] == budget:
                pairs.append((i, j))

    return pairs, comparisons


def pairs_for_budget_hashed(fares, budget):
    """Find matching index pairs using a dictionary."""
    pairs = []
    earlier_indices = {}
    lookups = 0

    for j, fare in enumerate(fares):
        needed = budget - fare

        matching_indices = earlier_indices.get(needed, [])
        lookups += 1

        for i in matching_indices:
            pairs.append((i, j))

        if fare not in earlier_indices:
            earlier_indices[fare] = []

        earlier_indices[fare].append(j)

    pairs.sort()

    return pairs, lookups


def cosine_similarity(a, b):
    """Calculate cosine similarity between two vectors."""
    dot_product = sum(x * y for x, y in zip(a, b))

    magnitude_a = sum(x * x for x in a) ** 0.5
    magnitude_b = sum(y * y for y in b) ** 0.5

    if magnitude_a == 0 or magnitude_b == 0:
        return 0.0

    return dot_product / (magnitude_a * magnitude_b)