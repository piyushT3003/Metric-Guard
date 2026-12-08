import {dictionary} from "../data"
import {Audit} from "../../components/Audit"
export default function Page(){return <><div className="kicker">QUERY INSPECTOR</div><h1>Audit definitions</h1><p>Paste aggregate queries separated by semicolons to compare their calculations and certified definitions.</p><Audit initial={dictionary()}/></>}

