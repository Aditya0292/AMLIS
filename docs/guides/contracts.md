# Contracts

Typed models in `libs/contracts/models.py` are the only way services talk to each other. No raw dicts between planes.
Changing a field = breaking change: bump `CONTRACT_VERSION`, update every consumer in the same PR, and get both Vedant and Aditya to approve.

## Version 0.2.0

[REPO] Contract timestamps require a timezone and are normalized to UTC. Probabilities must be finite and between zero and one. Routing values are read-only mappings in Python and retain their JSON object representation.

[REPO] `OHLCVBar.timestamp` is the close time of the bar. `knowable_at` records when that particular observation became available and must be at or after the close. The bar validates finite prices and volume and checks that the open and close are within the low and high.
