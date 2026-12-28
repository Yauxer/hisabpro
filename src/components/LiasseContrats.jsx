import { useEffect, useState } from 'react'
import { etatsAPI, peutEcrire } from '../services/api.js'
import { FormSection, InlineNotice } from './FormUX.jsx'

const BOUTONS = { LOCATIONS: 'Saisir les locations', INTERETS: 'Saisir les emprunts' }

const BARRE = { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8, marginTop: 8 }

function Champ({ champ, valeur, onChange, id }) {
  const commun = { id, style: { padding: '0 10px' }, value: valeur ?? '', onChange: e => onChange(e.target.value) }
  const saisie = champ.type === 'choix'
    ? <select {...commun}><option value="">Choisir…</option>{Object.entries(champ.options).map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
    : champ.type === 'date' ? <input type="date" {...commun} />
      : <input {...commun} inputMode={champ.type === 'texte' ? undefined : 'decimal'} maxLength={200} />
  return <div className="hp-field"><label htmlFor={id}>{champ.label}{champ.requis && <span className="hp-required"> *</span>}</label>{saisie}</div>
}

// Deux tableaux de la liasse que la comptabilité ne peut pas remplir : baux et emprunts hors banque.
export default function LiasseContrats({ exercice, onSaved }) {
  const [data, setData] = useState(null); const [erreur, setErreur] = useState('')
  const [code, setCode] = useState(null); const [lignes, setLignes] = useState([]); const [neant, setNeant] = useState(false); const [busy, setBusy] = useState(false)
  useEffect(() => {
    let actif = true
    etatsAPI.liasseContrats(exercice).then(d => { if (actif) setData(d) }).catch(e => { if (actif) setErreur(e.message) })
    return () => { actif = false }
  }, [exercice])
  if (!data) return erreur ? <InlineNotice tone="danger">{erreur}</InlineNotice> : null
  if (data.verrouillee) return <InlineNotice>Liasse finalisée : ces deux tableaux ne changent plus.</InlineNotice>
  if (!peutEcrire()) return null

  function ouvrir(c) { const s = data.saisies[c]; setErreur(''); setLignes(s.contenu.lignes || []); setNeant(Boolean(s.contenu.neant)); setCode(c) }
  const maj = (i, cle, v) => setLignes(ls => ls.map((l, j) => j === i ? { ...l, [cle]: v } : l))
  async function enregistrer() {
    setBusy(true); setErreur('')
    try { await etatsAPI.enregistrerLiasseContrats(exercice, code, { neant, lignes }); await onSaved(data.saisies[code].titre) }
    catch (e) { setErreur(e.message); setBusy(false) }
  }
  if (!code) return <div style={BARRE}>
    <span>Ces deux tableaux se remplissent à la main : la comptabilité ne contient pas ces informations.</span>
    {Object.keys(BOUTONS).map(c => <button key={c} type="button" className="hp-btn-primary" onClick={() => ouvrir(c)}>{BOUTONS[c]}</button>)}
  </div>

  const modele = data.saisies[code]
  return <FormSection title={modele.titre} description="Laissez vide ce que vous ne savez pas encore : la case sera signalée « à compléter ». Seuls les champs marqués * sont obligatoires.">
    {!lignes.length && <label><input type="checkbox" checked={neant} onChange={e => setNeant(e.target.checked)} /> Néant : rien à déclarer pour cet exercice</label>}
    {!lignes.length && !neant && modele.precedent.length > 0 && <p><button type="button" className="hp-btn-secondary" onClick={() => setLignes(modele.precedent)}>Reprendre les lignes de {exercice - 1}</button></p>}
    {lignes.map((l, i) => <FormSection key={i} title={`${modele.ligne} ${i + 1}`}
      action={<button type="button" className="hp-btn-danger" aria-label={`Retirer ${modele.ligne} ${i + 1}`} onClick={() => setLignes(ls => ls.filter((_, j) => j !== i))}>Retirer</button>}>
      <div className="hp-form-grid hp-form-grid--3">{modele.champs.map(c => <Champ key={c.cle} champ={c} id={`${code}-${i}-${c.cle}`} valeur={l[c.cle]} onChange={v => maj(i, c.cle, v)} />)}</div>
    </FormSection>)}
    {erreur && <InlineNotice tone="danger">{erreur}</InlineNotice>}
    <div style={{ ...BARRE, justifyContent: 'flex-end' }}>
      {!neant && <button type="button" className="hp-btn-secondary" disabled={busy} onClick={() => setLignes(ls => [...ls, {}])}>Ajouter une ligne</button>}
      <button type="button" className="hp-btn-secondary" disabled={busy} onClick={() => { setErreur(''); setCode(null) }}>Annuler</button>
      <button type="button" className="hp-btn-primary" disabled={busy} onClick={enregistrer}>Enregistrer</button>
    </div>
  </FormSection>
}
