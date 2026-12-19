import { useEffect, useRef, useState } from 'react'
import styles from '../pages/Parametres.module.css'
import { API_BASE, getToken, estAdmin, formatErreurAPI } from '../services/api.js'
import { notifier } from '../services/notifications.js'

// Lot 983 : couleur, modèle de mise en page et police des factures, devis,
// bons et avoirs. Seule l'apparence change : contenu et mentions restent identiques.

const COULEURS = [
  ['#1769AA', 'Bleu'], ['#1F4E79', 'Marine'], ['#2E7D32', 'Vert'], ['#00796B', 'Turquoise'],
  ['#8E1B3A', 'Bordeaux'], ['#C2410C', 'Orange'], ['#6D28D9', 'Violet'], ['#374151', 'Anthracite'],
]
const MODELES = [
  { val: 'classique', label: 'Classique', aide: "En-tête sobre, tableau à en-tête plein" },
  { val: 'bandeau', label: 'Bandeau', aide: "En-tête de la société dans un bandeau coloré" },
  { val: 'sobre', label: 'Épuré', aide: "Sans aplats : filets de couleur seulement" },
]
const POLICES = [
  { val: 'helvetica', label: 'Moderne (Helvetica)', famille: 'Helvetica, Arial, sans-serif' },
  { val: 'times', label: 'Classique (Times)', famille: '"Times New Roman", Times, serif' },
]

async function appel(methode, chemin, corps, binaire = false) {
  const r = await fetch(API_BASE + chemin, {
    method: methode,
    headers: { Authorization: `Bearer ${getToken()}`, ...(corps ? { 'Content-Type': 'application/json' } : {}) },
    body: corps ? JSON.stringify(corps) : undefined,
  })
  if (!r.ok) {
    const e = await r.json().catch(() => ({}))
    throw new Error(formatErreurAPI(e.detail) || `Erreur ${r.status}`)
  }
  return binaire ? r.blob() : r.json()
}

// Vignette schématique de chaque modèle, dans la couleur choisie.
function Vignette({ modele, couleur }) {
  const c = couleur || '#182230'
  const bande = modele === 'bandeau'
  const sobre = modele === 'sobre'
  return <svg viewBox="0 0 120 150" width="96" height="120" aria-hidden="true" style={{ display: 'block', margin: '0 auto' }}>
    <rect x="0.5" y="0.5" width="119" height="149" rx="3" fill="#fff" stroke="#D0D5DD" />
    {bande && <rect x="8" y="8" width="104" height="22" rx="1.5" fill={c} />}
    <rect x="13" y="13" width="34" height="4" rx="1" fill={bande ? '#fff' : '#344054'} />
    <rect x="13" y="20" width="24" height="3" rx="1" fill={bande ? '#fff' : '#98A2B3'} opacity={bande ? 0.8 : 1} />
    <rect x="76" y="12" width="31" height="6" rx="1" fill={bande ? '#fff' : (couleur || '#182230')} />
    {sobre && <line x1="8" y1="34" x2="112" y2="34" stroke={c} strokeWidth="1.2" />}
    <rect x="8" y="40" width="104" height="16" rx="1.5" fill={sobre ? '#fff' : '#F8FAFC'} stroke="#E4E7EC" />
    {sobre ? <line x1="8" y1="70" x2="112" y2="70" stroke={c} strokeWidth="1.4" /> : <rect x="8" y="62" width="104" height="8" fill={c} />}
    {[76, 84, 92].map(y => <line key={y} x1="8" y1={y} x2="112" y2={y} stroke="#E4E7EC" />)}
    <rect x="66" y="102" width="46" height="5" fill={sobre ? '#fff' : (bande ? `${c}22` : '#F8FAFC')} />
    <line x1="66" y1="101" x2="112" y2="101" stroke={c} strokeWidth="0.9" />
  </svg>
}

export default function ApparenceDocuments() {
  const [valeurs, setValeurs] = useState({ couleur: null, modele: 'classique', police: 'helvetica' })
  const [initial, setInitial] = useState(null)
  const [disponible, setDisponible] = useState(true)
  const [enCours, setEnCours] = useState(false)
  const [apercu, setApercu] = useState(null)
  const [apercuEnCours, setApercuEnCours] = useState(false)
  const urlApercu = useRef(null)
  // Choix bloqués tant que les réglages enregistrés ne sont pas lus : sinon leur
  // arrivée effacerait un choix déjà fait.
  const admin = estAdmin()
  const actif = admin && initial !== null

  useEffect(() => {
    appel('GET', '/api/societe/apparence-documents').then(r => {
      const v = { couleur: r.couleur, modele: r.modele, police: r.police }
      setValeurs(v); setInitial(v); setDisponible(r.disponible)
    }).catch(e => notifier.erreur(e.message))
    return () => { if (urlApercu.current) URL.revokeObjectURL(urlApercu.current) }
  }, [])

  const maj = (k, v) => setValeurs(p => ({ ...p, [k]: v }))
  const modifie = initial && JSON.stringify(initial) !== JSON.stringify(valeurs)

  async function voirApercu() {
    setApercuEnCours(true)
    try {
      const blob = await appel('POST', '/api/societe/apparence-documents/apercu', valeurs, true)
      if (urlApercu.current) URL.revokeObjectURL(urlApercu.current)
      urlApercu.current = URL.createObjectURL(blob)
      setApercu(urlApercu.current)
    } catch (e) { notifier.erreur(e.message) } finally { setApercuEnCours(false) }
  }

  async function enregistrer() {
    setEnCours(true)
    try {
      const r = await appel('PUT', '/api/societe/apparence-documents', valeurs)
      const v = { couleur: r.couleur, modele: r.modele, police: r.police }
      setValeurs(v); setInitial(v)
      notifier.succes('Apparence enregistrée : elle s’applique aux prochains PDF de factures, devis, bons et avoirs.')
    } catch (e) { notifier.erreur(e.message) } finally { setEnCours(false) }
  }

  const choix = (actif) => ({
    border: `1.5px solid ${actif ? 'var(--blue)' : 'var(--border-medium)'}`, borderRadius: 8, padding: 8,
    background: actif ? 'var(--bg-secondary)' : 'var(--bg-primary)', cursor: actif ? 'pointer' : 'default', textAlign: 'center',
  })

  return <div className={styles.card} aria-label="Apparence des documents">
    <div className={styles.cardHeader}>
      <span className={styles.cardTitle}><i className="ti ti-palette" aria-hidden="true" /> Apparence des factures et documents</span>
      <div style={{ display: 'flex', gap: 8 }}>
        <button type="button" className={styles.btnSec} onClick={voirApercu} disabled={apercuEnCours}>
          <i className={`ti ${apercuEnCours ? 'ti-loader-2 ti-spin' : 'ti-eye'}`} aria-hidden="true" /> Aperçu PDF
        </button>
        {admin && <button type="button" className={styles.btnPrim} onClick={enregistrer} disabled={enCours || !modifie || !disponible}>
          <i className="ti ti-device-floppy" aria-hidden="true" /> {enCours ? 'Enregistrement…' : 'Enregistrer'}
        </button>}
      </div>
    </div>
    <div className={styles.cardBody} style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      {!disponible && <div role="alert" style={{ fontSize: 12, padding: '8px 10px', borderRadius: 6, background: '#FAEEDA', color: '#854F0B' }}>
        La migration 133 n'est pas installée sur cette base : l'aperçu fonctionne, mais l'enregistrement est indisponible.
      </div>}
      {!admin && <div style={{ fontSize: 12, color: 'var(--text-tertiary)' }}>Seul un administrateur peut modifier l'apparence.</div>}

      <section>
        <div className={styles.label} style={{ marginBottom: 6, fontWeight: 600 }}>Couleur principale</div>
        <div role="radiogroup" aria-label="Couleur principale" style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
          <button type="button" role="radio" aria-checked={!valeurs.couleur} disabled={!actif} onClick={() => maj('couleur', null)}
            style={{ ...choix(!valeurs.couleur), padding: '6px 10px', fontSize: 12 }}>Couleurs d'origine</button>
          {COULEURS.map(([hex, nom]) => <button key={hex} type="button" role="radio" aria-checked={valeurs.couleur === hex} aria-label={nom} title={nom}
            disabled={!actif} onClick={() => maj('couleur', hex)}
            style={{ width: 30, height: 30, borderRadius: '50%', background: hex, cursor: actif ? 'pointer' : 'default',
              border: valeurs.couleur === hex ? '3px solid var(--text-primary)' : '2px solid #fff', boxShadow: '0 0 0 1px var(--border-medium)' }} />)}
          <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12 }}>
            Autre :
            <input type="color" aria-label="Couleur personnalisée" disabled={!actif} value={valeurs.couleur || '#182230'}
              onChange={e => maj('couleur', e.target.value.toUpperCase())} style={{ width: 36, height: 28, border: 'none', background: 'none' }} />
            <code style={{ fontSize: 11 }}>{valeurs.couleur || 'origine'}</code>
          </label>
        </div>
      </section>

      <section>
        <div className={styles.label} style={{ marginBottom: 6, fontWeight: 600 }}>Modèle de mise en page</div>
        <div role="radiogroup" aria-label="Modèle de mise en page" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(150px, 1fr))', gap: 10 }}>
          {MODELES.map(m => <button key={m.val} type="button" role="radio" aria-checked={valeurs.modele === m.val} disabled={!actif}
            onClick={() => maj('modele', m.val)} style={choix(valeurs.modele === m.val)}>
            <Vignette modele={m.val} couleur={valeurs.couleur} />
            <div style={{ fontSize: 13, fontWeight: 600, marginTop: 6 }}>{m.label}</div>
            <div style={{ fontSize: 11, color: 'var(--text-tertiary)' }}>{m.aide}</div>
          </button>)}
        </div>
      </section>

      <section>
        <div className={styles.label} style={{ marginBottom: 6, fontWeight: 600 }}>Police</div>
        <div role="radiogroup" aria-label="Police" style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
          {POLICES.map(p => <button key={p.val} type="button" role="radio" aria-checked={valeurs.police === p.val} disabled={!actif}
            onClick={() => maj('police', p.val)} style={{ ...choix(valeurs.police === p.val), padding: '8px 14px', fontFamily: p.famille, fontSize: 14 }}>
            {p.label}
          </button>)}
        </div>
      </section>

      <div style={{ fontSize: 11, color: 'var(--text-tertiary)' }}>
        S'applique aux PDF des factures, devis, bons de commande, bons de livraison et avoirs, y compris lors d'une réimpression.
        Le logo se règle dans la fiche société. Seule l'apparence change : montants, mentions légales et numérotation restent identiques.
      </div>

      {apercu && <iframe title="Aperçu de la facture" src={apercu} style={{ width: '100%', height: 620, border: '1px solid var(--border-light)', borderRadius: 8 }} />}
    </div>
  </div>
}
