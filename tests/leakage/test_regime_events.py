from datetime import UTC, datetime, timedelta
from io import StringIO
from pathlib import Path
from random import Random

from services.data_plane.calendar import CalendarStore
from services.regime.assessment import assess
from services.regime.hmm import ReturnObservation, fit_regime
from services.regime.shock import fit_shocks


def test_calendar_and_shock_channels_are_independent(tmp_path: Path) -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    rng = Random(17)
    rows = tuple(ReturnObservation(start + timedelta(days=i), rng.gauss(0, 0.01)) for i in range(150))
    training = rows[119].knowable_at
    hmm = fit_regime(rows, training)
    detector = fit_shocks(rows, training)
    previous = rows[-2].knowable_at
    cutoff = rows[-1].knowable_at
    stamp = cutoff.isoformat()
    header = "event_id,kind,event_time,knowable_at,consensus,actual,scheduled\n"
    db = CalendarStore(tmp_path / "calendar.db")
    db.load_csv(StringIO(header + f"cpi,CPI,{stamp},{stamp},3,4,true\n"))
    scheduled = assess(hmm, detector, rows, db.as_of, previous, cutoff)
    assert scheduled.scheduled_releases == ("cpi",)
    assert scheduled.state.shock_flag == scheduled.market_anomaly
    db.load_csv(StringIO(header + f"surprise,RATE,{stamp},{stamp},1,3,false\n"))
    both = assess(hmm, detector, rows, db.as_of, previous, cutoff)
    assert both.scheduled_releases == ("cpi",) and both.unscheduled_events == ("surprise",)
    assert both.state.shock_flag and both.state.regime_probs == scheduled.state.regime_probs
    assert not assess(hmm, detector, rows, db.as_of, cutoff, cutoff + timedelta(days=1)).unscheduled_events
