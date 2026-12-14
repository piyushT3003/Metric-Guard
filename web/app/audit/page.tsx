import {dictionary} from "../data"
import {Audit} from "../../components/Audit"
export default function Page(){return <><div className="kicker">QUERY INSPECTOR</div><h1>Audit definitions</h1><p>Compare two or more SQL versions of the same KPI and see exactly where their math differs from each other and from the certified definition.</p><p className="hint"><b>How to use:</b> pick an example below (or paste your own queries, separated by semicolons) and press <b>Run audit</b>. Differences are highlighted in the findings.</p><Audit initial={dictionary()}/></>}

