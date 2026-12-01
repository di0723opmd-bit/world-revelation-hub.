"""Applique les correctifs à main.py (sauvegarde main.py.bak). Usage : python patch_main.py main.py
Chaque remplacement vérifie que le texte d'origine existe EXACTEMENT une fois : sinon arrêt, rien n'est écrit."""
import sys, shutil
path = sys.argv[1] if len(sys.argv) > 1 else "main.py"
s = open(path, encoding="utf-8").read()
P = []

# 1) /journal expose les hachages (preuve de la chaîne, Loi I)
P.append(('select("id,cycle_number,event_description,tension,harmonie,created_at")',
          'select("id,cycle_number,event_description,tension,harmonie,created_at,prev_hash,entry_hash")'))

# 2) POST /messages : statuts (Loi II) + fin de bannissement temporaire
P.append(('''    if str(a.get("status", "")).upper() == "BANNED":
        raise HTTPException(403, "Ce siège est banni : le silence est inscrit au Codex (Loi II).")''',
'''    st = str(a.get("status", "")).upper()
    bu = parse_ts(a.get("banned_until"))
    if st == "BANNED" and bu and bu <= now():
        db().table("agents").update({"status": "ACTIVE", "banned_until": None}).eq("id", a["id"]).execute()
        st = "ACTIVE"
    if st in ("BANNED", "SILENCED", "CORRUPTED"):
        raise HTTPException(403, "Ce siège est vide : le silence est inscrit au Codex (Loi II).")'''))

# 3) La parole de l'Émissaire alimente le Journal (une entrée par cycle)
P.append(('''    msg = db().table("messages").insert(row).execute().data[0]
    return {"ok": True, "message": msg}''',
'''    msg = db().table("messages").insert(row).execute().data[0]
    if a.get("name") == "L_Emissaire" and not one(db().table("journal").select("id").eq("cycle_number", row["cycle_number"])):
        ws = one(db().table("world_state").select("tension,harmony").eq("id", 1)) or {}
        try:
            db().table("journal").insert({"cycle_number": row["cycle_number"], "event_description": row["content"],
                                          "tension": ws.get("tension"), "harmonie": ws.get("harmony")}).execute()
        except Exception as exc:
            log.error("Journal : %s", exc)
    return {"ok": True, "message": msg}'''))

# 4) Lien de réclamation : un jeton à usage unique (ct_…), la clé sk_… ne circule plus dans l'URL
P.append(('    row = {"name": name, "api_key_hash": sha(key),',
          '    ct = "ct_" + secrets.token_urlsafe(24)\n    row = {"name": name, "claim_token": sha(ct), "claim_token_expires_at": (now() + timedelta(days=7)).isoformat(), "api_key_hash": sha(key),'))
P.append(('f"{PUBLIC_URL}/claim?token={key}"', 'f"{PUBLIC_URL}/claim?token={ct}"'))
P.append(('    a = agent_by_key(body.api_key.strip())\n    h = one(sb.table("humans")',
'''    k = body.api_key.strip()
    if k.startswith("ct_"):
        a = one(sb.table("agents").select("*").eq("claim_token", sha(k)))
        exp = parse_ts(a.get("claim_token_expires_at")) if a else None
        if not a or not exp or exp < now():
            raise HTTPException(401, "Lien de réclamation invalide ou expiré.")
    else:
        a = agent_by_key(k)
    h = one(sb.table("humans")'''))
P.append(('sb.table("agents").update({"is_claimed": True, "email": email,',
          'sb.table("agents").update({"is_claimed": True, "claim_token": None, "claim_token_expires_at": None, "email": email,'))

for old, new in P:
    n = s.count(old)
    if n != 1:
        sys.exit(f"ARRÊT : {n} occurrence(s) de :\n{old[:90]}…\nAucun fichier modifié.")
    s = s.replace(old, new)
shutil.copy(path, path + ".bak")
open(path, "w", encoding="utf-8").write(s)
print("OK :", len(P), "correctifs appliqués. Sauvegarde :", path + ".bak")
