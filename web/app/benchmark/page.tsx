import {results} from "../data"
import {Benchmark} from "../../components/Benchmark"
import {Empty} from "../../components/UI"
export default function Page(){const r=results();return <><div className="kicker">EVALUATION</div><h1>Benchmark results</h1><p>How accurately MetricGuard detects and explains drift on a held-out test set, compared with simpler baselines.</p>{r?<Benchmark r={r}/>:<Empty/>}</>}

