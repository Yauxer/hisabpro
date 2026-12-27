import {useEffect,useState} from 'react'
import {personnelAPI as api} from '../services/api.js'
import {useValidationUnique} from '../data/PersonnelAccesContext.jsx'
import EtatVide from './EtatVide.jsx'
import {Champ,Erreur,Formulaire} from './PaieVariables.jsx'
import {pluriel} from '../utils/formatPaie.js'
import s from '../pages/Personnel.module.css'

const ETATS={DEMANDE:'À décider',APPROUVE:'Approuvée',REFUSE:'Refusée',ANNULE:'Annulée'}
const SEMAINE=['lundi','mardi','mercredi','jeudi','vendredi','samedi','dimanche']
const jour=v=>v?String(v).slice(0,10).split('-').reverse().join('/'):'—'
const nombre=v=>String(v).replace('.',',')
// Lot 987 : valeur proposée pour « payée par l'employeur » et rappel du Code du travail ; l'utilisateur décide.
const TYPES={
  CONGE_PAYE:['Congé payé',true,'Déduit du solde de congés. Le salaire est maintenu.'],
  CONGE_SANS_SOLDE:['Congé sans solde',false,'Le salaire est réduit.'],
  ABSENCE_NON_JUSTIFIEE:['Absence non justifiée',false,'Le salaire est réduit.'],
  MALADIE:['Maladie',false,'Non payée par l’employeur sauf contrat, convention ou règlement plus favorable (article 273).'],
  ACCIDENT_TRAVAIL:['Accident du travail',false,'Vérifiez l’indemnisation applicable avant de décider.'],
  MATERNITE:['Maternité',false,'Quatorze semaines (article 152). Vérifiez l’indemnisation par la CNSS.'],
  NAISSANCE:['Naissance',true,'Trois jours (article 269).'],
  EVENEMENT_FAMILIAL:['Événement familial',true,'Mariage, décès… (article 274). Payé aux salariés mensuels, sauf disposition contraire (article 276).'],
  AUTRE:['Autre',false,'Précisez le motif et indiquez si l’absence est payée.'],
}

export default function PersonnelAbsences({droits,aujourdHui}){
  const {cap,ecriture,user}=droits,seul=useValidationUnique(),autorise=cap('lire_identifiants_sensibles')
  const [statut,setStatut]=useState(''),[decalage,setDecalage]=useState(0),[revision,setRevision]=useState(0),[form,setForm]=useState(null)
  const [etat,setEtat]=useState({liste:null,soldes:null,erreur:''})
  useEffect(()=>{if(!autorise)return;let vivant=true
    Promise.all([api.absences({decalage,...(statut?{statut}:{})}),api.soldesConges()]).then(([liste,soldes])=>{if(vivant)setEtat({liste,soldes,erreur:''})})
      .catch(e=>{if(vivant)setEtat({liste:null,soldes:null,erreur:e.message})})
    return()=>{vivant=false}},[autorise,statut,decalage,revision])
  if(!autorise)return <div role="alert" className={s.notice}>Les absences peuvent révéler des données de santé : l’habilitation « Consulter les identifiants sensibles » est nécessaire.</div>
  const fini=()=>{setForm(null);setRevision(v=>v+1)},peutSaisir=ecriture&&cap('proposer'),peutDecider=a=>ecriture&&cap('approuver')&&(seul||a.prepare_par!==user?.id)
  const {liste,soldes}=etat
  return <><p className={s.notice}>Une absence non payée et approuvée réduit le salaire du mois dans « Calculer la paie du mois ». Une absence payée ne change pas le salaire.</p>
    <Erreur message={etat.erreur}/>{!liste&&!etat.erreur&&<p role="status">Chargement des absences…</p>}
    {liste&&<section className={s.carte} aria-label="Congés et absences"><div className={s.barre} style={{marginBottom:12}}><h2>Congés et absences</h2><div className={s.actions}>
      <Champ label="Statut"><select value={statut} onChange={e=>{setStatut(e.target.value);setDecalage(0)}}><option value="">Tous</option>{Object.entries(ETATS).map(([k,t])=><option key={k} value={k}>{t}</option>)}</select></Champ>
      {peutSaisir&&soldes.length>0&&<button className={s.primaire} onClick={()=>setForm({type:'absence'})}>Ajouter une absence</button>}</div></div>
      {!liste.total?<EtatVide icone="ti-calendar-off" titre="Aucune absence">{soldes.length?'Ajoutez un congé ou une absence pour la relier à la paie.':'Aucun salarié actif pour le moment.'}</EtatVide>
      :<div className={s.tableau}><table aria-label="Liste des absences"><thead><tr><th>Salarié</th><th>Absence</th><th>Période</th><th>Jours</th><th>Statut</th><th>Actions</th></tr></thead><tbody>
        {liste.elements.map(a=><tr key={a.id}><td>{a.nom}</td><td>{a.libelle}<small>{a.remuneree?'Payée':'Non payée'} · {a.motif}</small></td><td>{jour(a.date_debut)}{a.date_fin!==a.date_debut&&` au ${jour(a.date_fin)}`}</td>
          <td>{nombre(a.jours)}</td><td><span className={`${s.badge} ${a.statut==='APPROUVE'?s.vert:''}`}>{ETATS[a.statut]}</span>{a.motif_decision&&<small>{a.motif_decision}</small>}</td>
          <td><div className={s.actions}>{a.statut==='DEMANDE'&&peutDecider(a)&&<><button className={s.primaire} aria-label={`Approuver l’absence de ${a.nom} du ${jour(a.date_debut)}`} onClick={()=>setForm({type:'approuver',a})}>Approuver</button>
            <button className={s.secondaire} aria-label={`Refuser l’absence de ${a.nom} du ${jour(a.date_debut)}`} onClick={()=>setForm({type:'refuser',a})}>Refuser</button></>}
            {['DEMANDE','APPROUVE'].includes(a.statut)&&peutSaisir&&<button className={s.secondaire} aria-label={`Annuler l’absence de ${a.nom} du ${jour(a.date_debut)}`} onClick={()=>setForm({type:'annuler',a})}>Annuler</button>}</div></td></tr>)}</tbody></table></div>}
      {liste.total>25&&<div className={s.pagination}><span>{pluriel(liste.total,'absence')}</span><button className={s.secondaire} disabled={!decalage} onClick={()=>setDecalage(decalage-25)}>Précédent</button><button className={s.secondaire} disabled={decalage+25>=liste.total} onClick={()=>setDecalage(decalage+25)}>Suivant</button></div>}
    </section>}
    {soldes?.length>0&&<section className={s.carte} aria-label="Soldes de congés"><h2 style={{marginBottom:12}}>Soldes de congés à ce jour</h2>
      <div className={s.tableau}><table aria-label="Soldes de congés par salarié"><thead><tr><th>Salarié</th><th>Départ</th><th>Acquis</th><th>Pris</th><th>Solde estimé</th><th>Actions</th></tr></thead><tbody>
        {soldes.map(x=>{const c=x.conges;return <tr key={x.employe_id}><td>{x.nom}<small>{x.matricule}</small></td>
          {c?<><td>{nombre(c.depart)}<small>au {jour(c.date_reference)}</small></td><td>{nombre(c.acquis)}{c.anciennete!=='0'&&<small>+ {nombre(c.anciennete)} d’ancienneté</small>}</td><td>{nombre(c.pris)}{c.prevus!=='0'&&<small>+ {nombre(c.prevus)} à venir</small>}</td>
            <td><strong>{nombre(c.solde)}</strong>{!c.droit_ouvert&&<small>Droit ouvert le {jour(c.droit_ouvert_le)}</small>}</td></>:<td colSpan={4}>Solde de départ à renseigner</td>}
          <td>{peutSaisir&&<button className={s.secondaire} aria-label={`Solde de départ de ${x.nom}`} onClick={()=>setForm({type:'depart',x})}>{c?'Corriger le départ':'Renseigner'}</button>}</td></tr>})}</tbody></table></div>
      <p className={s.discret}>Estimation selon le Code du travail : 1,5 jour par mois de service (2 jours avant 18 ans), plus 1,5 jour par tranche de cinq ans d’ancienneté, 30 jours au plus par an (articles 231 et 232). Un contrat ou une convention peut prévoir plus.</p></section>}
    {form?.type==='absence'&&<Saisie salaries={soldes} aujourdHui={aujourdHui} onFermer={()=>setForm(null)} onFini={fini}/>}
    {form?.type==='depart'&&<Depart x={form.x} aujourdHui={aujourdHui} onFermer={()=>setForm(null)} onFini={fini}/>}
    {form?.a&&<Decision {...form} onFermer={()=>setForm(null)} onFini={fini}/>}
  </>
}

function Saisie({salaries,aujourdHui,onFermer,onFini}){
  const [v,setV]=useState({employe_id:'',type_absence:'CONGE_PAYE',remuneree:true,date_debut:aujourdHui(),date_fin:aujourdHui(),demi_journee:false,jour_repos:7,motif:''}),[feries,setFeries]=useState([])
  const mettre=x=>setV(p=>({...p,...x})),fixe=['CONGE_PAYE','CONGE_SANS_SOLDE','ABSENCE_NON_JUSTIFIEE'].includes(v.type_absence),unJour=v.date_debut===v.date_fin
  return <Formulaire titre="Ajouter une absence" libelle="Enregistrer l’absence" onFermer={onFermer} onEnvoyer={async()=>{
    await api.creerAbsence({...v,employe_id:Number(v.employe_id),demi_journee:unJour&&v.demi_journee,jours_feries:feries.filter(Boolean)});onFini()}}>
    <div className={s.grille}><Champ label="Salarié"><select required value={v.employe_id} onChange={e=>mettre({employe_id:e.target.value})}><option value="">Choisir…</option>{salaries.map(x=><option key={x.employe_id} value={x.employe_id}>{x.nom} · {x.matricule}</option>)}</select></Champ>
      <Champ label="Type d’absence"><select value={v.type_absence} onChange={e=>mettre({type_absence:e.target.value,remuneree:TYPES[e.target.value][1]})}>{Object.entries(TYPES).map(([k,t])=><option key={k} value={k}>{t[0]}</option>)}</select></Champ>
      <Champ label="Premier jour d’absence"><input required type="date" value={v.date_debut} onChange={e=>mettre({date_debut:e.target.value,...(e.target.value>v.date_fin?{date_fin:e.target.value}:{})})}/></Champ>
      <Champ label="Dernier jour d’absence"><input required type="date" min={v.date_debut} value={v.date_fin} onChange={e=>mettre({date_fin:e.target.value})}/></Champ>
      <Champ label="Jour de repos de la semaine"><select value={v.jour_repos} onChange={e=>mettre({jour_repos:Number(e.target.value)})}>{SEMAINE.map((j,i)=><option key={j} value={i+1}>{j}</option>)}</select></Champ>
      <Champ label="Motif"><input required maxLength={500} value={v.motif} onChange={e=>mettre({motif:e.target.value})}/></Champ></div>
    <p className={s.discret}>{TYPES[v.type_absence][2]}</p>
    {!fixe&&<label className={s.coche}><input type="checkbox" checked={v.remuneree} onChange={e=>mettre({remuneree:e.target.checked})}/>Payée par l’employeur</label>}
    {unJour&&<label className={s.coche}><input type="checkbox" checked={v.demi_journee} onChange={e=>mettre({demi_journee:e.target.checked})}/>Une demi-journée seulement</label>}
    {feries.map((f,i)=><div className={s.actions} key={i}><Champ label={`Jour férié ${i+1}`}><input required type="date" min={v.date_debut} max={v.date_fin} value={f} onChange={e=>setFeries(l=>l.map((x,j)=>j===i?e.target.value:x))}/></Champ>
      <button type="button" className={s.secondaire} onClick={()=>setFeries(l=>l.filter((_,j)=>j!==i))}>Retirer le jour férié {i+1}</button></div>)}
    <button type="button" className={s.secondaire} onClick={()=>setFeries(l=>[...l,''])}>Ajouter un jour férié compris dans l’absence</button>
    <p className={s.discret}>Le jour de repos et les jours fériés ne sont pas comptés comme jours d’absence.</p>
  </Formulaire>
}

function Depart({x,aujourdHui,onFermer,onFini}){
  const c=x.conges,[v,setV]=useState({date_reference:c?.date_reference||x.date_embauche||aujourdHui(),solde:c?.depart||'0',motif:''}),mettre=k=>e=>setV(p=>({...p,[k]:e.target.value}))
  return <Formulaire titre={`Solde de départ de ${x.nom}`} libelle="Enregistrer le solde" onFermer={onFermer} onEnvoyer={async()=>{await api.soldeDepart({employe_id:x.employe_id,...v});onFini()}}>
    <div className={s.grille}><Champ label="Date de départ"><input required type="date" max={aujourdHui()} min={x.date_embauche||undefined} value={v.date_reference} onChange={mettre('date_reference')}/></Champ>
      <Champ label="Jours restants à cette date"><input required type="number" step="0.5" min="-60" max="200" value={v.solde} onChange={mettre('solde')}/></Champ>
      <Champ label="Motif"><input required maxLength={500} value={v.motif} onChange={mettre('motif')}/></Champ></div>
    <p className={s.discret}>Pour un salarié entré récemment, gardez sa date d’embauche et 0 jour. Sinon, indiquez le solde connu à une date précise : HisabPro ajoute les droits et retire les congés payés à partir de cette date.</p>
  </Formulaire>
}

const ACTIONS={approuver:['Approuver l’absence','Approuver'],refuser:['Refuser l’absence','Refuser'],annuler:['Annuler l’absence','Confirmer l’annulation']}
function Decision({type,a,onFermer,onFini}){
  const [motif,setMotif]=useState('')
  return <Formulaire titre={ACTIONS[type][0]} libelle={ACTIONS[type][1]} onFermer={onFermer} onEnvoyer={async()=>{await api.deciderAbsence(a.id,type,{motif});onFini()}}>
    <p>{a.nom} · {a.libelle} · {jour(a.date_debut)} au {jour(a.date_fin)} · {nombre(a.jours)} jour(s) · {a.remuneree?'payée':'non payée'}</p>
    <Champ label="Motif de la décision"><input required maxLength={500} value={motif} onChange={e=>setMotif(e.target.value)}/></Champ></Formulaire>
}
