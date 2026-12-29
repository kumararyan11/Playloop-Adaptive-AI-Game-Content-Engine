"""Reproducible synthetic robustness and online-policy experiments."""
import copy, json, random, statistics
from pathlib import Path
from engine import CATALOG, baseline_validate, validate, rank, arm
from collections import Counter

def evaluate():
    # Positive = acceptable card. Mutations are explicitly labeled unacceptable.
    cases=[]
    for ref in CATALOG.values():
        cases.append(("clean",True,copy.deepcopy(ref)))
        for name in ("wrong_answer","duplicate_choice","unknown_source","topic_swap","modified_prompt","modified_explanation"):
            c=copy.deepcopy(ref)
            if name=="wrong_answer": c["answer"]=(c["answer"]+1)%4
            elif name=="duplicate_choice": c["choices"][1]=c["choices"][0]
            elif name=="unknown_source": c["id"]="nonexistent"
            elif name=="topic_swap": c["topic"]="unrelated"
            elif name=="modified_prompt": c["prompt"]="What is the answer to this unrelated question?"
            elif name=="modified_explanation": c["explanation"]="This conclusion is unsupported."
            cases.append((name,False,c))
    def metric(fn):
        counts=Counter()
        failures=Counter()
        for label,valid,c in cases:
            accept=fn(c)
            counts[("t" if valid==accept else "f")+("p" if accept else "n")]+=1
            if not valid and accept: failures[label]+=1
        tp,fp,tn,fnn=(counts[k] for k in ("tp","fp","tn","fn"))
        return {"tp":tp,"fp":fp,"tn":tn,"fn":fnn,"acceptance_precision":tp/(tp+fp),"valid_retention":tp/(tp+fnn),"invalid_rejection_rate":tn/(tn+fp),"false_accepts_by_type":dict(failures)}
    # Synthetic stationary reward probabilities; not user data or real uplift.
    cards=list(CATALOG.values())
    arms=sorted({arm(c) for c in cards})
    outcomes={"random":[],"adaptive":[]}
    for seed in range(100):
        gen=random.Random(seed)
        probs={a:gen.uniform(.12,.82) for a in arms}
        for policy in outcomes:
            rng=random.Random(seed+1000)
            reward_rng=random.Random(seed+2000)
            # same simulated environment and random reward draws per round
            events=[]; total=0
            for t in range(250):
                card=rng.choice(cards) if policy=="random" else rank(cards,events,rng)[0]
                positive=reward_rng.random()<probs[arm(card)]
                total+=positive
                events.append({"id":card["id"],"session":str(t),"event":"complete" if positive else "skip"})
            outcomes[policy].append(total/250)
    diffs=[b-a for a,b in zip(outcomes["random"],outcomes["adaptive"])]
    mean=statistics.mean(diffs); se=statistics.stdev(diffs)/(len(diffs)**.5)
    return {"benchmark":{"cards":len(CATALOG),"cases":len(cases),"baseline":metric(baseline_validate),"grounded":metric(lambda c:not validate(c))},"simulation":{"runs":100,"rounds_per_run":250,"random_engagement":statistics.mean(outcomes["random"]),"adaptive_engagement":statistics.mean(outcomes["adaptive"]),"difference":mean,"approx_95_ci":[mean-1.96*se,mean+1.96*se],"note":"Synthetic stationary Bernoulli rewards; no real player experiment."}}

if __name__=="__main__":
    result=evaluate()
    Path(__file__).with_name("data").joinpath("evaluation.json").write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
