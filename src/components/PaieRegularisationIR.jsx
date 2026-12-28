import { useEffect, useState } from 'react'
import { paieBulletinsAPI as api } from '../services/api.js'
import { Champ, Erreur, Formulaire } from './PaieVariables.jsx'
import { mad, moisLibelle } from '../utils/formatPaie.js'
import { notifier } from '../services/notifications.js'
import s from '../pages/Personnel.module.css'

const MOIS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre']
const ETATS = { PRET: 'Prêt', FAIT: 'Fait', A_COMPLETER: 'À compléter', A_CONFIRMER: 'À confirmer', AUTRE_EMPLOYEUR: 'Par le salarié', SANS: 'Non régularisé', A_REFAIRE: 'À refaire', NON_DISPONIBLE: 'Non disponible' }

// Lot 992 : impôt de l'année, en décembre ou au départ du salarié. N'apparaît que si le mois est concerné.
export default function PaieRegularisationIR({ mois, revision, peutSaisir, coche, setCoche, onConcernes }) {
  const [etat, setEtat] = useState({ data: null, erreur: '' }), [form, setForm] = useState(null), [version, setVersion] = useState(0)
  useEffect(() => {
    if (!mois) return
    let actif = true
    api.regularisations(mois + '-01').then(data => { if (actif) { setEtat({ data, erreur: '' }); onConcernes(data.elements.length > 0) } })
      .catch(e => { if (actif) { setEtat({ data: null, erreur: e.message }); onConcernes(false) } })
    return () => { actif = false }
  }, [mois, revision, version, onConcernes])
  const d = etat.data
  if (etat.erreur) return <Erreur message={etat.erreur} />
  if (!d?.elements.length) return null
  return <section className={s.carte} aria-label="Impôt de l’année"><h2>Impôt de l’année {d.annee}</h2>
    <p className={s.discret}>Chaque mois, l’impôt est calculé comme si le salaire restait le même toute l’année. Avec le dernier bulletin de l’année, HisabPro recalcule l’impôt sur le total réel et corrige la différence.</p>
    {peutSaisir && <label className={s.coche}><input type="checkbox" checked={coche} onChange={e => setCoche(e.target.checked)} />Régulariser l’impôt de l’année avec la paie de {moisLibelle(mois)}</label>}
    <div className={s.tableau}><table aria-label="Régularisation par salarié"><thead><tr><th>Salarié</th><th>État</th><th>Avant ce mois</th><th style={{ whiteSpace: 'nowrap' }}>Action</th></tr></thead><tbody>
      {d.elements.map(x => <tr key={x.employe_id}><td>{x.nom}</td>
        <td><span className={`${s.badge} ${['PRET', 'FAIT'].includes(x.etat) ? s.vert : ''}`}>{ETATS[x.etat]}</span>{x.message && <small>{x.message}</small>}</td>
        <td>{x.mois_connus.length} mois<small>Brut imposable : {mad(x.brut_connu)}</small><small>Impôt retenu : {mad(x.ir_connu)}</small></td>
        <td>{peutSaisir && d.saisie_disponible && !x.bulletin_id && x.etat !== 'NON_DISPONIBLE' ? <button className={s.secondaire} aria-label={`Compléter l’année de ${x.nom}`} onClick={() => setForm(x)}>Compléter l’année</button> : '—'}</td></tr>)}
    </tbody></table></div>
    {form && <Annee x={form} annee={d.annee} mois={Number(mois.slice(5, 7))} onFermer={() => setForm(null)} onFini={() => { setForm(null); setVersion(v => v + 1); notifier.succes('Situation de l’année enregistrée.') }} />}
  </section>
}

function Annee({ x, annee, mois, onFermer, onFini }) {
  const r = x.situation?.reprise, premier = x.date_embauche?.slice(0, 4) === String(annee) ? Number(x.date_embauche.slice(5, 7)) : 1
  const connus = new Set(x.mois_connus.filter(m => !r || m < r.du || m > r.au)), libres = MOIS.map((_, i) => i + 1).filter(m => m >= premier && m < mois && !connus.has(m))
  const [seul, setSeul] = useState(x.situation?.seul_employeur == null ? '' : x.situation.seul_employeur ? 'oui' : 'non'), [avec, setAvec] = useState(!!r || libres.length > 0)
  const [v, setV] = useState(() => ({ du: r?.du || libres[0] || 1, au: r?.au || libres.at(-1) || 1, brut_imposable: r?.brut_imposable || '', base_frais: r?.base_frais || '', cotisations: r?.cotisations || '',
    autres_deductions: r?.autres_deductions || '0', ir_retenu: r?.ir_retenu || '', personnes_charge: r?.personnes_charge ?? '', reference: r?.reference || '' }))
  const [motif, setMotif] = useState(''), mettre = k => e => { const w = e.target.value; setV(p => ({ ...p, [k]: w })) }
  const montant = (k, label, aide = {}) => <Champ label={label}><input required type="number" step="0.01" min="0" value={v[k]} onChange={mettre(k)} {...aide} /></Champ>
  const choix = (k, label) => <Champ label={label}><select value={v[k]} onChange={mettre(k)}>{MOIS.map((m, i) => i + 1 < mois && <option key={m} value={i + 1}>{m}</option>)}</select></Champ>
  return <Formulaire titre={`Année ${annee} de ${x.nom}`} libelle="Enregistrer" onFermer={onFermer} onEnvoyer={async () => {
    await api.situationIR({ employe_id: x.employe_id, annee, seul_employeur: seul === '' ? null : seul === 'oui', motif,
      reprise: avec ? { ...v, du: Number(v.du), au: Number(v.au), personnes_charge: Number(v.personnes_charge) } : null }); onFini()
  }}>
    <Champ label="Autre employeur dans l’année"><select value={seul} onChange={e => setSeul(e.target.value)}><option value="">Non précisé</option><option value="oui">Non, un seul employeur en {annee}</option><option value="non">Oui, un autre employeur en {annee}</option></select></Champ>
    <p className={s.discret}>Nécessaire si le salarié est arrivé ou parti en cours d’année. Demandez-lui de le confirmer par écrit. S’il a eu un autre employeur, il doit déclarer lui-même tous ses revenus.</p>
    <label className={s.coche}><input type="checkbox" checked={avec} onChange={e => setAvec(e.target.checked)} />Des salaires de {annee} ont été payés en dehors de HisabPro</label>
    {avec && <><p className={s.discret}>Reprenez les totaux de vos anciens bulletins, pour les mois indiqués seulement.</p><div className={s.grille}>{choix('du', 'Du mois de')}{choix('au', 'Au mois de')}
      {montant('brut_imposable', 'Brut imposable (MAD)')}{montant('base_frais', 'Brut imposable sans les avantages en argent ou en nature (MAD)')}
      {montant('cotisations', 'Cotisations salariales déduites (MAD)')}{montant('autres_deductions', 'Autres déductions (MAD)')}
      {montant('ir_retenu', 'Impôt retenu (MAD)')}<Champ label="Personnes à charge"><input required type="number" min="0" max="20" value={v.personnes_charge} onChange={mettre('personnes_charge')} /></Champ>
      <Champ label="Justificatif"><input required maxLength={300} placeholder="Ex. bulletins de janvier à juin" value={v.reference} onChange={mettre('reference')} /></Champ></div></>}
    <Champ label="Motif"><input required maxLength={500} value={motif} onChange={e => setMotif(e.target.value)} /></Champ>
  </Formulaire>
}
