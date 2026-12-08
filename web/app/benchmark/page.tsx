import {results} from "../data"
import {Benchmark} from "../../components/Benchmark"
import {Empty} from "../../components/UI"
export default function Page(){const r=results();return <><div className="kicker">EVALUATION</div><h1>Benchmark</h1><p>Measured drift detection, attribution, and baseline errors on a frozen test split.</p>{r?<Benchmark r={r}/>:<Empty/>}</>}

