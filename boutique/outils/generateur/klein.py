"""klein.py travaux.json : [{"entree":..,"sortie":..,"l":768,"h":960,"prompt":..,"graine":7}]  FLUX.2 klein 4B sur processeur (bf16/AMX)."""
import sys,json,time,gc,torch
from PIL import Image
from diffusers import Flux2KleinPipeline
D=__file__.rsplit("/",1)[0]+"/hf"; J=json.load(open(sys.argv[1])); t=time.time(); torch.set_num_threads(4); log=lambda *a:print(round(time.time()-t),"s",*a,flush=True)
with torch.inference_mode():
    p=Flux2KleinPipeline.from_pretrained(D,transformer=None,vae=None,torch_dtype=torch.bfloat16)
    E={j["prompt"]:None for j in J}
    for k in E: E[k]=p.encode_prompt(prompt=k)[0]
    log("textes encodés"); del p; gc.collect()
    p=Flux2KleinPipeline.from_pretrained(D,text_encoder=None,tokenizer=None,torch_dtype=torch.bfloat16); log("modèle chargé")
    for j in J:
        r=[Image.open(x).convert("RGB") for x in (j["entree"] if isinstance(j["entree"],list) else [j["entree"]])]
        im=p(image=r,prompt_embeds=E[j["prompt"]],height=j["h"],width=j["l"],num_inference_steps=j.get("pas",4),guidance_scale=1.0,generator=torch.Generator().manual_seed(j.get("graine",7)),callback_on_step_end=lambda a,i,*b:(log("pas",i+1),{})[1]).images[0]
        im.save(j["sortie"]); log(j["sortie"])
