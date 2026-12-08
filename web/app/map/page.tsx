import {results} from "../data"
import {Empty} from "../../components/UI"
import {DriftMap} from "../../components/Map"
export default function Page(){const r=results();return <><div className="kicker">DEFINITION EXPLORER</div><h1>Drift Map</h1><p>Core nodes are certified metrics. Satellites farther from their core have a higher drift score.</p>{r?<DriftMap rows={r.map}/>:<Empty/>}</>}

