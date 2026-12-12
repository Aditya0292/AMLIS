# Volatility HMM and shock detector

[REPO] The forward-filtered Gaussian HMM provides ordered low, transitional and high volatility probabilities. A rank-one linear autoencoder flags return windows with unusually large reconstruction errors. Neither output approves paper execution.

[REPO] The synthetic detector fixtures train through June 28, 2024 at 21:00 UTC and test June 29 to October 26, 2024 at 21:00 UTC. This detection experiment applies no market execution or cost model. Accuracies and repeated alarms are reported with the fixtures and figures. [Detector results](../benchmarks/tier3-findings.md)

[REPO] HMM classifications can change repeatedly within a latent regime. A shock can trigger additional flags until its return leaves the reconstruction window. The replay fits local snapshots from the recorded prefix and does not publish persistent release weights. [Detector implementation](../../services/regime/)
