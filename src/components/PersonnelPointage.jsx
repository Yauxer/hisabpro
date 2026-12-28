import {useEffect,useState} from 'react'
import {personnelAPI as api} from '../services/api.js'
import {useValidationUnique} from '../data/PersonnelAccesContext.jsx'
import EtatVide from './EtatVide.jsx'
import {Champ,Erreur,Formulaire} from './PaieVariables.jsx'
import {moisLibelle} from '../utils/formatPaie.js'
import {notifier} from '../services/notifications.js'
import s from '../pages/Personnel.module.css'

const ETATS={BROUILLON:'À approuver',APPROUVE:'Approuvé',ANNULE:'Annulé'}
const SEMAINE=['lundi','mardi','mercredi','jeudi','vendredi','samedi','dimanche']
const nombre=v=>String(v).replace('.',',')
const jour=v=>v?String(v).slice(0,10).split('-').reverse().join('/'):'—'
const nomJour=d=>SEMAINE[(new Date(d+'T12:00:00').getDay()+6)%7]
const duree=m=>m<60?`${m} min`:`${Math.floor(m/60)} h ${String(m%60).padStart(2,'0')}`
// Lot 988 : heures payées en plus du salaire de base ; majorations du Code du travail, articles 201 et 224.
const HEURES=[['hs_jour','Jour, +25 %'],['hs_nuit','Nuit, +50 %'],['hs_repos_jour','Jour de repos, +50 %'],['hs_repos_nuit','Nuit d’un jour de repos, +100 %'],['heures_ferie','Jour férié travaillé, +100 %']]
const PAYE={horaire:'Payé à l’heure',journaliere:'Payé à la journée'}
const auTemps=p=>p==='horaire'||p==='journaliere'
const VIDE=['','','','']

export default function PersonnelPointage({droits,aujourdHui}){
  const {cap,ecriture}=droits,[mois,setMois]=useState(()=>aujourdHui().slice(0,7)),[ouvert,setOuvert]=useState(null)
  const [etat,setEtat]=useState({data:null,erreur:''}),[revision,setRevision]=useState(0),[form,setForm]=useState(null)
  useEffect(()=>{if(!mois)return;let vivant=true
    api.pointages(mois+'-01').then(data=>{if(vivant)setEtat({data,erreur:''})}).catch(e=>{if(vivant)setEtat({data:null,erreur:e.message})})
    return()=>{vivant=false}},[mois,revision])
  const {data}=etat,regler=ecriture&&cap('approuver')&&cap('lire_remuneration'),fini=()=>{setForm(null);setRevision(v=>v+1)}
  if(ouvert)return <Feuille key={ouvert.employe_id+mois} e={ouvert} mois={mois} droits={droits} aujourdHui={aujourdHui} onFermer={()=>{setOuvert(null);setRevision(v=>v+1)}}/>
  return <><p className={s.notice}>Notez les heures de travail de chaque salarié. Une fois le pointage approuvé, « Calculer la paie du mois » ajoute les heures supplémentaires au bulletin. Le pointage est facultatif pour un salaire au mois ; il est obligatoire pour un salaire à l’heure ou à la journée.</p>
    <div className={s.barre}><Champ label="Mois du pointage"><input type="month" value={mois} onChange={e=>setMois(e.target.value)}/></Champ></div>
    <Erreur message={etat.erreur}/>{!data&&!etat.erreur&&<p role="status">Chargement du pointage…</p>}
    {data&&<section className={s.carte} aria-label="Pointage du mois"><h2 style={{marginBottom:12}}>Pointage de {moisLibelle(mois)}</h2>
      {!data.elements.length?<EtatVide icone="ti-clock-off" titre="Aucun salarié ce mois-ci">Créez un salarié et faites approuver son dossier pour suivre ses heures.</EtatVide>
      :<div className={s.tableau}><table aria-label="Pointage par salarié"><thead><tr><th>Salarié</th><th>Heures</th><th>Heures supp.</th><th>Ancienneté</th><th>Statut</th><th>Actions</th></tr></thead><tbody>
        {data.elements.map(x=>{const a=x.anciennete;return <tr key={x.employe_id}><td>{x.nom}<small>{x.matricule}</small>{auTemps(x.periodicite)&&<small>{PAYE[x.periodicite]}</small>}
            {x.duree&&<small>{nombre(x.duree.heures_semaine)} h par semaine : {x.duree.jours.map(j=>SEMAINE[j-1]).join(', ')}</small>}
            {regler&&data.durees_disponibles&&<button className={s.lien} aria-label={`Durée du travail de ${x.nom}`} onClick={()=>setForm({type:'duree',x})}>Durée du travail</button>}</td>
          <td>{x.jours_pointes?<>{nombre(x.heures)} h<small>{x.jours_pointes} jour{x.jours_pointes>1?'s':''}</small></>:'—'}</td>
          <td>{x.supplementaires==='0'?'—':nombre(x.supplementaires)+' h'}{x.cumul_annuel!=='0'&&<small>{nombre(x.cumul_annuel)} h approuvées dans l’année</small>}{x.alerte&&<small style={{color:'var(--red)'}}>{x.alerte}</small>}</td>
          <td>{a.annees} an{a.annees>1?'s':''}<small>{a.taux?`Prime de ${a.taux} %`:!a.taux_legal?'Pas encore de prime':a.regle===null?`Prime de ${a.taux_legal} % à régler`:'Prime non calculée'}</small>
            {a.cas_particulier&&<small>Cas particulier : {a.cas_particulier.motif}</small>}{regler&&<button className={s.lien} aria-label={`Cas particulier d’ancienneté de ${x.nom}`} onClick={()=>setForm({type:'cas',x})}>Cas particulier</button>}</td>
          <td>{x.feuille?<span className={`${s.badge} ${x.feuille.statut==='APPROUVE'?s.vert:''}`}>{ETATS[x.feuille.statut]}</span>:'—'}</td>
          <td><button className={s.secondaire} aria-label={`Ouvrir le pointage de ${x.nom}`} onClick={()=>setOuvert(x)}>{x.feuille||!ecriture||!cap('proposer')?'Ouvrir':'Saisir'}</button></td></tr>})}</tbody></table></div>}
    </section>}
    {data&&<Reglages r={data.reglage} mois={mois} modifiable={regler} onModifier={()=>setForm({type:'reglage'})}/>}
    {form?.type==='reglage'&&<FormReglage r={data.reglage} mois={mois} onFermer={()=>setForm(null)} onFini={fini}/>}
    {form?.type==='duree'&&<FormDuree x={form.x} r={data.reglage} mois={mois} onFermer={()=>setForm(null)} onFini={fini}/>}
    {form?.type==='cas'&&<FormCas x={form.x} mois={mois} aujourdHui={aujourdHui} onFermer={()=>setForm(null)} onFini={fini}/>}
  </>
}

function Reglages({r,mois,modifiable,onModifier}){
  return <section className={s.carte} aria-label="Durée du travail et ancienneté"><div className={s.barre} style={{marginBottom:12}}><h2>Durée du travail et ancienneté</h2>
      {modifiable&&<button className={r.choisi?s.secondaire:s.primaire} onClick={onModifier}>{r.choisi?'Modifier':'Régler'}</button>}</div>
    <div className={s.grille}><p>Prime d’ancienneté : <strong>{!r.choisi?'à régler':r.anciennete?'calculée automatiquement':'non calculée'}</strong></p>
      <p>Durée normale : <strong>{nombre(r.heures_semaine)} h par semaine</strong>, {Number(r.heures_annuelles).toLocaleString('fr-FR')} h par an</p>
      <p>Repos : <strong>{SEMAINE[r.jour_repos-1]}</strong> · Nuit : {r.agricole?'20 h à 5 h (activité agricole)':'21 h à 6 h'}</p>
      {r.heure_debut&&<p>Horaire habituel : <strong>{r.heure_debut} à {r.heure_fin}</strong></p>}</div>
    {r.choisi?<p className={s.discret}>En vigueur depuis {moisLibelle(r.a_partir_de)}.</p>
      :<p className={s.discret}>Durée légale utilisée en attendant votre choix pour {moisLibelle(mois)}. La prime d’ancienneté est due par la loi après deux ans de service, sauf si le salaire tient déjà compte de l’ancienneté (Code du travail, article 350).</p>}
  </section>
}

function FormReglage({r,mois,onFermer,onFini}){
  const [v,setV]=useState({a_partir_de:mois,anciennete:r.anciennete??true,heures_semaine:r.heures_semaine,heures_annuelles:r.heures_annuelles,jour_repos:r.jour_repos,agricole:r.agricole,heure_debut:r.heure_debut||'',heure_fin:r.heure_fin||'',motif:''})
  const mettre=x=>setV(p=>({...p,...x}))
  return <Formulaire titre="Durée du travail et ancienneté" libelle="Enregistrer le réglage" onFermer={onFermer} onEnvoyer={async()=>{
    await api.reglerPointage({...v,a_partir_de:v.a_partir_de+'-01',heure_debut:v.heure_debut||null,heure_fin:v.heure_fin||null});onFini()}}>
    <div className={s.grille}><Champ label="À partir du mois"><input required type="month" value={v.a_partir_de} onChange={e=>mettre({a_partir_de:e.target.value})}/></Champ>
      <Champ label="Jour de repos de la semaine"><select value={v.jour_repos} onChange={e=>mettre({jour_repos:Number(e.target.value)})}>{SEMAINE.map((j,i)=><option key={j} value={i+1}>{j}</option>)}</select></Champ>
      <Champ label="Heures normales par semaine"><input required type="number" step="0.25" min="1" max="60" value={v.heures_semaine} onChange={e=>mettre({heures_semaine:e.target.value})}/></Champ>
      <Champ label="Heures normales par an"><input required type="number" step="0.25" min="52" max="2496" value={v.heures_annuelles} onChange={e=>mettre({heures_annuelles:e.target.value})}/></Champ>
      <Champ label="Arrivée habituelle (facultatif)"><input type="time" value={v.heure_debut} onChange={e=>mettre({heure_debut:e.target.value})}/></Champ>
      <Champ label="Départ habituel (facultatif)"><input type="time" value={v.heure_fin} onChange={e=>mettre({heure_fin:e.target.value})}/></Champ></div>
    <p className={s.discret}>Durée légale : 44 heures par semaine ou 2 288 heures par an ; 2 496 heures par an dans l’agriculture (article 184). Les heures par an servent à calculer le salaire d’une heure. L’horaire habituel sert à repérer les retards ; il ne change pas la paie.</p>
    <label className={s.coche}><input type="checkbox" checked={v.anciennete} onChange={e=>mettre({anciennete:e.target.checked})}/>Calculer la prime d’ancienneté</label>
    <p className={s.discret}>5 % après 2 ans, 10 % après 5 ans, 15 % après 12 ans, 20 % après 20 ans, 25 % après 25 ans (article 350). Le nouveau taux s’applique dès le mois où il est atteint. Décochez seulement si vos salaires tiennent déjà compte de l’ancienneté.</p>
    <label className={s.coche}><input type="checkbox" checked={v.agricole} onChange={e=>mettre({agricole:e.target.checked})}/>Activité agricole (nuit de 20 h à 5 h)</label>
    <Champ label="Motif"><input required maxLength={500} value={v.motif} onChange={e=>mettre({motif:e.target.value})}/></Champ>
  </Formulaire>
}

function FormDuree({x,r,mois,onFermer,onFini}){
  const toutes=[1,2,3,4,5,6,7].filter(j=>j!==r.jour_repos),[v,setV]=useState({a_partir_de:mois,propre:true,heures_semaine:x.duree?.heures_semaine??r.heures_semaine,jours:x.duree?.jours??toutes,motif:''}),mettre=k=>setV(p=>({...p,...k}))
  return <Formulaire titre={`Durée du travail de ${x.nom}`} libelle="Enregistrer la durée" onFermer={onFermer} onEnvoyer={async()=>{
    if(v.propre&&!v.jours.length)throw new Error('Choisissez au moins un jour de travail.')
    await api.reglerDureeTravail({employe_id:x.employe_id,a_partir_de:v.a_partir_de+'-01',heures_semaine:v.propre?v.heures_semaine:null,jours:v.propre?v.jours:null,motif:v.motif});onFini()}}>
    <p>Pour un temps partiel, ou des jours de travail différents de ceux de la société.</p>
    <label className={s.coche}><input type="checkbox" checked={!v.propre} onChange={e=>mettre({propre:!e.target.checked})}/>Suivre la durée de la société ({nombre(r.heures_semaine)} h par semaine)</label>
    <div className={s.grille}><Champ label="À partir du mois"><input required type="month" value={v.a_partir_de} onChange={e=>mettre({a_partir_de:e.target.value})}/></Champ>
      {v.propre&&<Champ label="Heures par semaine"><input required type="number" step="0.25" min="1" max="60" value={v.heures_semaine} onChange={e=>mettre({heures_semaine:e.target.value})}/></Champ>}</div>
    {v.propre&&<fieldset style={{border:0,padding:0,margin:0}}><legend>Jours de travail</legend><div style={{display:'flex',flexWrap:'wrap',gap:'4px 16px'}}>{SEMAINE.map((n,i)=><label key={n} className={s.coche}><input type="checkbox" checked={v.jours.includes(i+1)} onChange={e=>mettre({jours:e.target.checked?[...v.jours,i+1].sort():v.jours.filter(j=>j!==i+1)})}/>{n}</label>)}</div></fieldset>}
    <p className={s.discret}>Au-delà de cette durée, les heures sont comptées comme supplémentaires (article 197). Pour un salaire au mois, le salaire de la fiche doit déjà être celui du temps partiel : HisabPro ne le réduit pas.</p>
    <Champ label="Motif"><input required maxLength={500} value={v.motif} onChange={e=>mettre({motif:e.target.value})}/></Champ>
  </Formulaire>
}

function FormCas({x,mois,aujourdHui,onFermer,onFini}){
  const c=x.anciennete.cas_particulier,[v,setV]=useState({a_partir_de:mois,anciennete:c?c.calculee:true,date_anciennete:'',motif:''}),mettre=k=>setV(p=>({...p,...k}))
  return <Formulaire titre={`Ancienneté de ${x.nom}`} libelle="Enregistrer le cas particulier" onFermer={onFermer} onEnvoyer={async()=>{
    await api.reglerPointage({employe_id:x.employe_id,a_partir_de:v.a_partir_de+'-01',anciennete:v.anciennete,date_anciennete:v.anciennete&&v.date_anciennete||null,motif:v.motif});onFini()}}>
    <p>Ancienneté comptée depuis le {jour(x.anciennete.depuis)}.</p>
    <label className={s.coche}><input type="checkbox" checked={v.anciennete} onChange={e=>mettre({anciennete:e.target.checked})}/>Suivre la règle de la société pour ce salarié</label>
    <div className={s.grille}><Champ label="À partir du mois"><input required type="month" value={v.a_partir_de} onChange={e=>mettre({a_partir_de:e.target.value})}/></Champ>
      {v.anciennete&&<Champ label="Compter l’ancienneté depuis (facultatif)"><input type="date" max={aujourdHui()} value={v.date_anciennete} onChange={e=>mettre({date_anciennete:e.target.value})}/></Champ>}
      <Champ label="Motif"><input required maxLength={500} value={v.motif} onChange={e=>mettre({motif:e.target.value})}/></Champ></div>
    <p className={s.discret}>Décochez si le contrat de ce salarié prévoit déjà un salaire lié à l’ancienneté. Indiquez une autre date si le salarié a déjà travaillé dans l’entreprise (article 351). Sans date, HisabPro utilise la date d’embauche.</p>
  </Formulaire>
}

const versLigne=j=>{const [a,b]=j.plages;return {ferie:j.ferie,t:[a?.[0]||'',a?.[1]||'',b?.[0]||'',b?.[1]||''],autres:j.plages.slice(2)}}
const NOMS=['Arrivée','Pause','Reprise','Départ']
// Une seule période : arrivée et départ, sans pause.
function plages({t,autres}){const [a,p,r,d]=t
  if(!t.some(Boolean))return autres
  if(a&&p&&r&&d)return [[a,p],[r,d],...autres]
  if(a&&!r&&(p||d)&&!(p&&d))return [[a,p||d],...autres]
  return null}

function Feuille({e,mois,droits,aujourdHui,onFermer}){
  const {cap,ecriture,user}=droits,seul=useValidationUnique(),periode=mois+'-01'
  const [d,setD]=useState(null),[lignes,setLignes]=useState({}),[manuel,setManuel]=useState(false),[h,setH]=useState({}),[quantite,setQuantite]=useState(''),[note,setNote]=useState('')
  const [modele,setModele]=useState(['08:00','12:00','14:00','18:00']),[change,setChange]=useState(false),[erreur,setErreur]=useState(''),[occupe,setOccupe]=useState(false),[decision,setDecision]=useState(null)
  function recevoir(r){setD(r);setLignes(Object.fromEntries(r.jours.map(j=>[j.date,versLigne(j)])));const f=r.feuille;setManuel(f?.mode_heures==='MANUEL');setNote(f?.note||'');setQuantite(f?.quantite_travail??'')
    setH(Object.fromEntries(HEURES.map(([k])=>[k,f?f[k]:'0'])));setChange(false)}
  useEffect(()=>{let vivant=true;api.pointage(e.employe_id,periode).then(r=>{if(vivant)recevoir(r)}).catch(x=>{if(vivant)setErreur(x.message)});return()=>{vivant=false}},[e.employe_id,periode])
  const temps=auTemps(d?.periodicite),unite=d?.periodicite==='horaire'?'h':'j'
  const f=d?.feuille,saisie=ecriture&&cap('proposer')&&d&&!d.est_beneficiaire&&f?.statut!=='APPROUVE'
  const modifier=(date,x)=>{setLignes(l=>({...l,[date]:{...l[date],...x}}));setChange(true)}
  const quitter=()=>{if(!change||window.confirm('Quitter sans enregistrer les heures saisies ?'))onFermer()}
  function remplir(){setErreur('');const p=plages({t:modele,autres:[]});if(!p?.length)return setErreur('Horaire habituel incomplet : indiquez l’arrivée et le départ, avec la pause et la reprise s’il y en a une.')
    setLignes(l=>{const n={...l};for(const j of d.jours)if(j.date<=aujourdHui()&&!j.repos&&!j.absence&&!j.hors_contrat&&!l[j.date].ferie&&!l[j.date].t.some(Boolean))n[j.date]={...l[j.date],t:[...modele]};return n});setChange(true)}
  async function enregistrer(){setErreur('')
    const jours=[];for(const j of d.jours){const p=plages(lignes[j.date]);if(!p)return setErreur(`Horaires incomplets le ${jour(j.date)} : indiquez l’arrivée et le départ, avec la pause et la reprise s’il y en a une.`);if(p.length||lignes[j.date].ferie)jours.push({date:j.date,ferie:lignes[j.date].ferie,plages:p})}
    setOccupe(true)
    try{await api.enregistrerPointage({employe_id:e.employe_id,periode,revision:f?.revision||0,jours,mode_heures:manuel?'MANUEL':'POINTAGE',note:note.trim()||null,...(manuel&&temps&&quantite!==''?{quantite_travail:quantite}:{}),...(manuel?Object.fromEntries(HEURES.map(([k])=>[k,h[k]||'0'])):{})})
      recevoir(await api.pointage(e.employe_id,periode));notifier.succes('Pointage enregistré.')}catch(x){setErreur(x.message)}finally{setOccupe(false)}}
  return <><div className={s.barre} style={{marginBottom:12}}><h2>{e.nom} · {moisLibelle(mois)}</h2><button className={s.secondaire} onClick={quitter}>Retour au pointage du mois</button></div>
    <Erreur message={erreur}/>{!d&&!erreur&&<p role="status">Chargement des heures…</p>}
    {d&&<>
      {f&&<p className={s.notice}><span className={`${s.badge} ${f.statut==='APPROUVE'?s.vert:''}`}>{ETATS[f.statut]}</span> {f.statut==='APPROUVE'?'Pour corriger ces heures, annulez ce pointage puis saisissez-le de nouveau.':'La paie de ce salarié attend l’approbation de ce pointage.'}</p>}
      {d.est_beneficiaire&&<p className={s.notice}>Vos propres heures doivent être saisies et approuvées par une autre personne.</p>}
      <section className={s.carte} aria-label="Résumé du mois"><div className={s.grille}><p>Heures travaillées : <strong>{nombre(d.heures)} h</strong> sur {d.jours_pointes} jour{d.jours_pointes>1?'s':''}</p>
        <p>Jours de travail sans pointage ni absence : <strong>{d.jours_sans_pointage}</strong></p>
        {d.reglage.heure_debut&&<p>Retards : <strong>{duree(d.retard_minutes)}</strong> · Départs anticipés : <strong>{duree(d.depart_minutes)}</strong></p>}</div>
        {temps?<p className={s.discret}>{PAYE[d.periodicite]} : seul le temps noté ici est payé, avec les jours fériés et les congés payés approuvés.</p>
          :<p className={s.discret}>Un jour sans pointage ou un retard ne réduit pas le salaire. Pour retirer un jour, ajoutez une absence non payée dans « Congés & absences ».</p>}</section>
      {temps&&<section className={s.carte} aria-label="Temps à payer"><h2 style={{marginBottom:12}}>Temps à payer</h2>
        {f&&d.temps_paye?<><div className={s.grille}><p>{d.periodicite==='horaire'?'Heures travaillées':'Jours travaillés'} : <strong>{nombre(d.temps_paye.travail)} {unite}</strong></p>
          <p>Jours fériés payés : <strong>{nombre(d.temps_paye.feries)} {unite}</strong></p><p>Congés et absences payés : <strong>{nombre(d.temps_paye.conges)} {unite}</strong></p></div>
          {d.temps_paye.notes.map(n=><p key={n} className={s.notice}>{n}</p>)}</>:<p>Enregistrez le pointage pour voir le temps à payer.</p>}
        <p className={s.discret}>{d.periodicite==='horaire'?'Toutes les heures pointées sont payées au taux de l’heure ; les heures supplémentaires ajoutent leur majoration.':'Un jour pointé vaut une journée, ou une demi-journée s’il ne dépasse pas la moitié de la durée habituelle.'} Un jour férié non travaillé est payé si le salarié a travaillé dans les 13 jours qui précèdent (article 219).</p></section>}
      <section className={s.carte} aria-label="Heures par jour"><h2 style={{marginBottom:12}}>Heures par jour</h2>
        {saisie&&<div className={s.barre} style={{marginBottom:12}}>{NOMS.map((n,i)=><Champ key={n} label={i===3?'Départ habituel':n+' habituelle'}><input type="time" value={modele[i]} onChange={x=>setModele(m=>m.map((v,k)=>k===i?x.target.value:v))}/></Champ>)}
          <button type="button" className={s.secondaire} onClick={remplir}>Remplir les jours vides</button></div>}
        <div className={s.tableau}><table aria-label="Heures par jour" style={{minWidth:720}}><thead><tr><th>Jour</th>{NOMS.map(n=><th key={n}>{n}</th>)}<th>Férié</th><th>Heures</th></tr></thead><tbody>
          {d.jours.map(j=>{const l=lignes[j.date]||{t:VIDE,autres:[]},quand=jour(j.date),infos=[j.repos&&'Repos',j.absence&&(j.absence==='1'?'Absent':'Absent une demi-journée'),j.hors_contrat&&'Hors contrat',j.retard>0&&`Retard ${duree(j.retard)}`,j.depart_anticipe>0&&`Départ ${duree(j.depart_anticipe)} plus tôt`,j.plus_de_dix_heures&&'Plus de 10 heures',l.autres.length>0&&'Troisième période enregistrée'].filter(Boolean)
            return <tr key={j.date}><td style={{minWidth:120}}><span style={{whiteSpace:'nowrap'}}>{nomJour(j.date)} {quand.slice(0,5)}</span>{infos.map(x=><small key={x}>{x}</small>)}</td>
              {NOMS.map((n,i)=><td key={n}><div className={s.champ}><input type="time" aria-label={`${n} le ${quand}`} style={{minWidth:104}} disabled={!saisie||occupe||j.hors_contrat} value={l.t[i]} onChange={x=>modifier(j.date,{t:l.t.map((v,k)=>k===i?x.target.value:v)})}/></div></td>)}
              <td><input type="checkbox" aria-label={`Jour férié le ${quand}`} disabled={!saisie||occupe} checked={!!l.ferie} onChange={x=>modifier(j.date,{ferie:x.target.checked})}/></td><td>{j.heures==='0'?'—':nombre(j.heures)+' h'}</td></tr>})}</tbody></table></div>
        <p className={s.discret}>Sans pause, remplissez seulement l’arrivée et le départ. Un départ après minuit reste sur le jour de l’arrivée. Cochez les jours fériés, même non travaillés.</p></section>
      <section className={s.carte} aria-label="Heures à payer en plus"><div className={s.formulaire}><h2>Heures à payer en plus du salaire</h2>
        {saisie&&<label className={s.coche}><input type="checkbox" checked={manuel} disabled={occupe} onChange={x=>{setManuel(x.target.checked);setChange(true)}}/>{temps?'Saisir le temps travaillé et ces heures à la main':'Saisir ces heures à la main'}</label>}
        {manuel&&temps&&(saisie?<Champ label={d.periodicite==='horaire'?'Heures travaillées dans le mois, au total':'Jours travaillés dans le mois'}><input required type="number" step={unite==='h'?'0.01':'0.5'} min="0" max={unite==='h'?744:31} disabled={occupe} value={quantite} onChange={x=>{setQuantite(x.target.value);setChange(true)}}/></Champ>
          :<p>{d.periodicite==='horaire'?'Heures travaillées':'Jours travaillés'} : <strong>{nombre(quantite)} {unite}</strong></p>)}
        <div className={s.grille}>{HEURES.map(([k,t])=>manuel&&saisie?<Champ key={k} label={t}><input type="number" step="0.01" min="0" max="744" disabled={occupe} value={h[k]} onChange={x=>{setH(p=>({...p,[k]:x.target.value}));setChange(true)}}/></Champ>:<p key={k}>{t} : <strong>{nombre(manuel||f?.statut==='APPROUVE'?h[k]:d.calcul[k])} h</strong></p>)}</div>
        {!manuel&&<p className={s.discret}>Calculées à l’enregistrement : au-delà de {nombre(d.reglage.heures_semaine)} heures par semaine, du lundi au dimanche (articles 197 et 201). Une semaine à cheval sur deux mois est payée avec le mois où elle se termine. Un jour férié, un congé payé ou un accident du travail réduit la durée normale de la semaine (article 200).</p>}
        {!manuel&&d.notes.map(n=><p key={n} className={s.notice}>{n}</p>)}
        <Champ label={manuel?'Source des heures saisies':'Note (facultatif)'}><input maxLength={500} disabled={!saisie||occupe} value={note} onChange={x=>{setNote(x.target.value);setChange(true)}}/></Champ></div></section>
      <div className={s.actions}>{saisie&&<button className={f&&!change?s.secondaire:s.primaire} disabled={occupe} onClick={enregistrer}>{occupe?'Enregistrement…':'Enregistrer le pointage'}</button>}
        {f?.statut==='BROUILLON'&&ecriture&&cap('approuver')&&!d.est_beneficiaire&&(seul||f.prepare_par!==user?.id)&&<button className={change?s.secondaire:s.primaire} disabled={occupe||change} title={change?'Enregistrez d’abord vos modifications.':undefined} onClick={()=>setDecision('approuver')}>Approuver le pointage</button>}
        {f&&ecriture&&cap('proposer')&&!d.est_beneficiaire&&<button className={s.secondaire} disabled={occupe} onClick={()=>setDecision('annuler')}>Annuler le pointage</button>}</div>
    </>}
    {decision&&<Decision type={decision} e={e} mois={mois} f={f} onFermer={()=>setDecision(null)} onFini={async()=>{setDecision(null);setErreur('');try{recevoir(await api.pointage(e.employe_id,periode))}catch(x){setErreur(x.message)}}}/>}
  </>
}

function Decision({type,e,mois,f,onFermer,onFini}){
  const [motif,setMotif]=useState(''),ok=type==='approuver'
  return <Formulaire titre={ok?'Approuver le pointage':'Annuler le pointage'} libelle={ok?'Approuver':'Confirmer l’annulation'} onFermer={onFermer} onEnvoyer={async()=>{await api.deciderPointage(f.id,type,{motif,revision:f.revision});await onFini()}}>
    <p>{e.nom} · {moisLibelle(mois)}</p><ul>{HEURES.filter(([k])=>f[k]!=='0').map(([k,t])=><li key={k}>{t} : {nombre(f[k])} h</li>)}</ul>
    {HEURES.every(([k])=>f[k]==='0')&&<p>Aucune heure à payer en plus du salaire.</p>}
    <Champ label="Motif de la décision"><input required maxLength={500} value={motif} onChange={x=>setMotif(x.target.value)}/></Champ></Formulaire>
}
