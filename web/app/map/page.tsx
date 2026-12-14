import {results} from "../data"
import {Empty} from "../../components/UI"
import {DriftMap} from "../../components/Map"
export default function Page(){const r=results();return <><div className="kicker">DEFINITION EXPLORER</div><h1>Drift Map</h1><p>A bird’s-eye view of every dashboard’s version of each KPI. The core is the certified dictionary; each gold dot is one implementation, scored by how far its math drifts.</p><p className="hint"><b>How to use:</b> pick a group on the left (All, Drifting, Consistent, High severity), then click any implementation to see its findings, the impact on the numbers and the certified SQL.</p>{r?<DriftMap rows={r.map}/>:<Empty/>}</>}

