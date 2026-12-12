"""Linux-only hardware chat. Model selects tools but cannot supply arguments."""
import json
import re
import subprocess
from pathlib import Path
from model import chat

COMMANDS = {
    "storage": ["lsblk","-J","-b","-d","-o","NAME,TYPE,SIZE,ROTA,TRAN,MODEL"],
    "gpu": ["lspci","-nn"],
    "upgrade": ["dmidecode","--type","memory"],
    "cpu": ["lscpu"]
}
PATH = "/usr/bin:/bin:/usr/sbin:/sbin"


def run(key):
    try:
        return subprocess.run(COMMANDS[key], env={"PATH":PATH, "LC_ALL":"C"},
                              timeout=5, check=True, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                              text=True, errors="replace").stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def fields(text):
    return {k.strip():v.strip() for line in text.splitlines()
            for k,sep,v in [line.partition(":")] if sep}


def capacity(value):
    match = re.fullmatch(r"(\d+) (MB|GB|TB)",value)
    if match:
        return int(match[1]) * {"MB":1/1024,"GB":1,"TB":1024}[match[2]]


def parse_dmi(text):
    arrays = re.split(r"(?m)^Physical Memory Array\s*$", text)[1:]
    if len(arrays) != 1:
        return {}
    board = fields(arrays[0].split("Memory Device")[0])
    slots = [fields(s.split("Handle ")[0]).get("Size","")
             for s in re.split(r"(?m)^Memory Device\s*$", text)[1:]]
    if not slots or str(len(slots)) != board.get("Number Of Devices"):
        return {}
    sizes = [0 if s=="No Module Installed" else capacity(s) for s in slots]
    if None in sizes:
        return {}
    return dict(installed=sum(sizes), free=sizes.count(0), slots=len(slots),
                maximum=capacity(board.get("Maximum Capacity","")))


def inspect(key):
    if key == "ram":
        info = fields(Path("/proc/meminfo").read_text())
        return {k:round(int(info[k].split()[0])/1048576,2)
                for k in ("MemTotal","MemAvailable") if k in info}
    raw = run(key)
    if key == "upgrade":
        return parse_dmi(raw)
    if key == "cpu":
        if not raw:
            proc = Path("/proc/cpuinfo").read_text()
            count = len(re.findall(r"(?m)^processor\s*:", proc))
            info = fields(proc)
            fallback = {"CPU(s)":str(count)} if count else {}
            if info.get("model name"):
                fallback["Model name"] = info["model name"]
            return fallback
        info = fields(raw)
        return {k:info[k] for k in ("Model name","CPU(s)","Architecture","Core(s) per socket","Socket(s)") if k in info}
    if key == "gpu":
        return [line.split(" ",1)[-1] for line in raw.splitlines()
                if re.search("VGA compatible|3D controller|Display controller",line,re.I)]
    if key == "storage" and raw:
        return [dict(name=d["name"], model=d.get("model") or "", gb=round(int(d["size"])/1e9,1),
                     interface=d.get("tran") or ("nvme" if d["name"].startswith("nvme") else "unknown interface"),
                     media={True:"rotational",False:"non-rotational"}.get(d.get("rota"),"unknown media"))
                for d in json.loads(raw)["blockdevices"] if d["type"]=="disk" and not d["name"].startswith("zram")]
    return {}


def answer(key):
    try:
        data = inspect(key)
        if not data:
            if key == "upgrade":
                return answer("ram")+" I can't verify slots or board limits. Firmware data may be incomplete or dmidecode may need permission. Check the laptop manual."
            return "I couldn't verify "+key+" information. The tool may be missing or access restricted."
        if key == "ram":
            result = f"Linux sees {data['MemTotal']} GiB of usable RAM."
            if "MemAvailable" in data:
                result += f" About {data['MemAvailable']} GiB is available now."
            return result
        if key == "upgrade":
            total, limit = data["installed"], data["maximum"]
            result = f"Firmware reports {total:g} GiB installed and {data['free']} of {data['slots']} slots empty."
            if limit and limit>=total:
                result += f" Board limit {limit:g} GiB, leaving {limit-total:g} GiB of total capacity."
            else:
                result += " Board limit unknown."
            if not data["free"]:
                result += " Expansion may require replacing a module."
            return result+" Check the manual for soldered memory and per-slot limits."
        if key == "cpu":
            return ", ".join(("Logical CPUs" if k=="CPU(s)" else k)+": "+v for k,v in data.items())
        if key == "gpu":
            return "Detected graphics controllers — "+", ".join(data)
        return "\n".join("{name} {model} — {gb} GB, {interface}, {media}".format(**d) for d in data)
    except (ValueError, OSError, KeyError, TypeError, AttributeError, IndexError):
        return "I couldn't reliably parse the "+key+" data."


TOOLS = {"ram":"usable and available memory", "upgrade":"RAM modules, slots and expansion limits",
         "cpu":"processor and logical cores", "gpu":"graphics controllers", "storage":"disks, SSD, NVMe, capacity"}
SCHEMAS = [dict(type="function", function=dict(name=k, description=v,
           parameters=dict(type="object",properties={},additionalProperties=False))) for k,v in TOOLS.items()]


def choose(question, last=None):
    q = question.lower()
    result = chat("Select relevant inspection tools only. No arguments. Previous topic: "+str(last), question, SCHEMAS)
    selected = []
    calls = result.get("tool_calls")
    if isinstance(calls,list):
        for call in calls:
            fn = call.get("function") if isinstance(call, dict) else None
            if isinstance(fn,dict) and fn.get("arguments",{}) == {} and fn.get("name") in list(TOOLS):
                selected.append(fn["name"])
    if selected:
        return list(dict.fromkeys(selected))
    patterns = {"gpu":"gpu|graphics|video card", "cpu":"cpu|processor|cores?|threads?",
                "storage":"ssd|nvme|disk|drive|storage|hdd", "ram":"ram|memory"}
    selected = [k for k,p in patterns.items() if re.search(r"\b("+p+r")\b", q)]
    if re.search(r"slots?|upgrade|expand|add|maximum|more|support",q) and ("ram" in selected or
            (not selected and (last in ("ram","upgrade") or "slot" in q))):
        selected = [k for k in selected if k!="ram"]+["upgrade"]
    if not selected and last and re.search(r"how much|available|tell me more|what model|again",q):
        return [last]
    return selected


def main():
    last = None
    print("Ask about RAM, upgrades, CPU, GPU or storage. Type exit to quit.")
    while True:
        try:
            q = input("You > ").strip()[:1000]
        except (KeyboardInterrupt, EOFError):
            break
        if q.lower() in ("exit","quit"):
            break
        keys = choose(q,last)
        if not keys:
            print("I don't know. Please name a supported hardware component.")
        for key in keys:
            print(answer(key))
            last = key


if __name__ == "__main__":
    main()
