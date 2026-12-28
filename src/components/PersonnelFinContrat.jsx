import {useEffect,useState} from 'react'
import {personnelAPI as api} from '../services/api.js'
import {useValidationUnique} from '../data/PersonnelAccesContext.jsx'
import {Champ,Erreur,Formulaire} from './PaieVariables.jsx'
import {moisLibelle} from '../utils/formatPaie.js'
import {notifier} from '../services/notifications.js'
import s from '../pages/Personnel.module.css'

const jour=v=>v?String(v).slice(0,10).split('-').reverse().join('/'):'—'
const mad=v=>`${Number(v).toLocaleString('fr-FR',{minimumFractionDigits:2,maximumFractionDigits:2})} MAD`
const pluriel=(n,m)=>`${n} ${m}${n>1&&!m.endsWith('s')?'s':''}`
const duree=p=>p?p.mois?`${p.mois} mois`:`${p.jours} jours`:''
const ETATS={BROUILLON:'À approuver',APPROUVE:'Approuvé'}

function Montants({r}){
  return <><div className={s.tableau}><table aria-label="Indemnités de fin de contrat"><thead><tr><th>Indemnité</th><th>Montant brut</th><th>Dont hors IR</th><th>Dont hors CNSS et AMO</th></tr></thead><tbody>
      {r.lignes.map(x=><tr key={x.code}><td>{x.libelle}</td><td>{mad(x.montant)}</td><td>{mad(x.hors_ir)}</td><td>{mad(x.hors_cnss)}</td></tr>)}
      <tr><td><strong>Total à payer en plus du salaire</strong></td><td><strong data-testid="total-fin-contrat">{mad(r.total)}</strong></td><td>{mad(r.hors_ir)}</td><td>{mad(r.hors_cnss)}</td></tr></tbody></table></div>
    {r.tranches.length>0&&<p className={s.discret}>Licenciement, minimum légal : {r.tranches.map(t=>`${pluriel(t.annees,'an')} × ${t.heures_par_an} h`).join(' + ')} = {r.heures} h, soit {mad(r.licenciement_legal)}.</p>}
    {r.prime_etalee&&<p className={s.discret}>Impôt de la prime étalé sur quatre ans, montant fourni : {mad(r.prime_etalee.impot)}.</p>}
    {r.notes.map(n=><p className={s.discret} key={n}>{n}</p>)}</>
}

// Lot 991 : congés non pris, préavis et licenciement, payés avec le mois de sortie.
export default function PersonnelFinContrat({dossier:d,droits,onChange}){
  const {cap,ecriture}=droits,unique=useValidationUnique(),[etat,setEtat]=useState({data:null,erreur:''}),[form,setForm]=useState(null),[revision,setRevision]=useState(0)
  const visible=!!d.date_sortie_approuvee&&cap('lire_remuneration')&&cap('lire_identifiants_sensibles')
  useEffect(()=>{if(!visible)return;let vivant=true
    api.finContrat(d.employe_id).then(data=>{if(vivant)setEtat({data,erreur:''})}).catch(e=>{if(vivant)setEtat({data:null,erreur:e.message})})
    return()=>{vivant=false}},[d.employe_id,d.revision,visible,revision])
  if(!visible)return null
  const {data}=etat,f=data?.fin,x=data?.faits,modifiable=ecriture&&data&&!data.bulletin_id&&!data.est_beneficiaire
  const fini=message=>{setForm(null);setRevision(v=>v+1);notifier.succes(message);onChange?.()}
  return <section className={s.carte} aria-label="Indemnités de fin de contrat"><div className={s.barre} style={{marginBottom:12}}><h2>Indemnités de fin de contrat</h2>{f&&<span className={`${s.badge} ${f.statut==='APPROUVE'?s.vert:''}`}>{ETATS[f.statut]}</span>}</div>
    <Erreur message={etat.erreur}/>{!data&&!etat.erreur&&<p role="status">Chargement de la fin de contrat…</p>}
    {data&&<><p>Contrat {x.contrat}, du {jour(x.date_embauche)} au {jour(x.date_sortie)}, soit {x.anciennete.annees?pluriel(x.anciennete.annees,'an')+' et ':''}{x.anciennete.mois} mois de présence.</p>
      {f?<><p style={{margin:'8px 0'}}><strong>{data.motifs[f.saisie.motif]}</strong></p><Montants r={f.resultat}/></>
        :<p className={s.discret}>Rien n’est préparé. Les congés non pris sont dus quel que soit le motif de départ, après un mois de travail au moins.</p>}
      {data.bulletin_id?<p className={s.notice}>La paie de {moisLibelle(x.date_sortie.slice(0,7))} est établie. Pour changer ces indemnités, annulez d’abord le bulletin.</p>
        :f?.statut==='APPROUVE'&&<p className={s.notice}>Ces montants seront ajoutés au bulletin de {moisLibelle(x.date_sortie.slice(0,7))} avec « Calculer la paie du mois ».</p>}
      {modifiable&&<div className={s.actions} style={{marginTop:12}}>
        {cap('proposer')&&f?.statut!=='APPROUVE'&&<button className={f?s.secondaire:s.primaire} onClick={()=>setForm('saisie')}>{f?'Modifier les indemnités':'Préparer les indemnités'}</button>}
        {f?.statut==='BROUILLON'&&cap('approuver')&&(unique||f.prepare_par!==droits.user?.id)&&<button className={s.primaire} onClick={()=>setForm('approuver')}>Approuver les indemnités</button>}
        {f&&cap('proposer')&&<button className={s.secondaire} onClick={()=>setForm('annuler')}>Annuler les indemnités</button>}</div>}</>}
    {form==='saisie'&&<Saisie data={data} eid={d.employe_id} onFermer={()=>setForm(null)} onFini={()=>fini('Indemnités enregistrées. Elles restent à approuver.')}/>}
    {['approuver','annuler'].includes(form)&&<Decision type={form} f={f} onFermer={()=>setForm(null)} onFini={()=>fini(form==='approuver'?'Indemnités approuvées.':'Indemnités annulées.')}/>}
  </section>
}

function Saisie({data,eid,onFermer,onFini}){
  const p=data.proposition,x=data.faits,f=data.fin,a=f?.saisie
  const [v,setV]=useState(()=>a?{...a,preavis_reference:a.preavis_reference||'',reference_accord:a.reference_accord||'',licenciement_convenu:a.licenciement_convenu??'',dommages:Number(a.dommages)?a.dommages:'',
      indemnite_convenue:Number(a.indemnite_convenue)?a.indemnite_convenue:'',indemnite_reference:a.indemnite_reference||'',plafond_cnss:a.plafond_cnss??p.plafond_cnss??'',ir_etale:a.ir_etale??'',ir_etale_reference:a.ir_etale_reference||''}
    :{motif:'',categorie:p.categorie||'',jours_conge:p.jours_conge??'',salaire_mensuel:p.salaire_mensuel,salaire_moyen:p.salaire_moyen,preavis_mois:0,preavis_jours:0,preavis_reference:'',delegue:false,licenciement_convenu:'',dommages:'',accord:'AUCUN',reference_accord:'',indemnite_convenue:'',indemnite_reference:'',plafond_cnss:p.plafond_cnss??'',ir_etale:'',ir_etale_reference:''})
  const [etale,setEtale]=useState(a?.ir_etale!=null)
  const legal=x.preavis_legal?.[v.categorie],[preavis,setPreavis]=useState(()=>!a||!a.preavis_mois&&!a.preavis_jours?'NON':legal&&legal.mois===a.preavis_mois&&legal.jours===a.preavis_jours?'ENTIER':'PARTIE')
  const [calcul,setCalcul]=useState({r:null,erreur:''}),mettre=k=>e=>{const w=e.target.value;setV(q=>({...q,[k]:w}))}
  const licencie=v.motif==='LICENCIEMENT',avecDommages=licencie||v.motif==='FAUTE_GRAVE',retraite=v.motif==='RETRAITE',convenue=retraite||v.motif==='DEPART_VOLONTAIRE'
  const avecPrime=convenue&&Number(v.indemnite_convenue)>0,avecEtale=retraite&&avecPrime&&etale
  const duPreavis=preavis==='ENTIER'&&legal?legal:preavis==='PARTIE'?{mois:Number(v.preavis_mois)||0,jours:Number(v.preavis_jours)||0}:{mois:0,jours:0}
  const corps={motif:v.motif,categorie:v.categorie,jours_conge:v.jours_conge,salaire_mensuel:v.salaire_mensuel,salaire_moyen:v.salaire_moyen,preavis_mois:duPreavis.mois,preavis_jours:duPreavis.jours,
    preavis_reference:v.preavis_reference||null,delegue:licencie&&v.delegue,licenciement_convenu:licencie&&v.licenciement_convenu!==''?v.licenciement_convenu:null,
    dommages:avecDommages&&v.dommages!==''?v.dommages:'0',accord:avecDommages?v.accord:'AUCUN',reference_accord:avecDommages&&v.accord!=='AUCUN'?v.reference_accord||null:null,
    indemnite_convenue:avecPrime?v.indemnite_convenue:'0',indemnite_reference:avecPrime?v.indemnite_reference||null:null,plafond_cnss:avecPrime&&v.plafond_cnss!==''?v.plafond_cnss:null,
    ir_etale:avecEtale&&v.ir_etale!==''?v.ir_etale:null,ir_etale_reference:avecEtale?v.ir_etale_reference||null:null}
  const cle=JSON.stringify(corps),complet=v.motif&&v.categorie&&v.jours_conge!==''&&v.salaire_mensuel!==''&&v.salaire_moyen!==''
  useEffect(()=>{if(!complet){setCalcul({r:null,erreur:''});return}
    let vivant=true;const t=setTimeout(()=>api.calculerFinContrat(eid,JSON.parse(cle)).then(r=>{if(vivant)setCalcul({r,erreur:''})}).catch(e=>{if(vivant)setCalcul({r:null,erreur:e.message})}),350)
    return()=>{vivant=false;clearTimeout(t)}},[cle,complet,eid])
  return <Formulaire titre="Indemnités de fin de contrat" libelle="Enregistrer les indemnités" onFermer={onFermer} onEnvoyer={async()=>{await api.enregistrerFinContrat({employe_id:eid,revision:f?.revision||0,saisie:corps});onFini()}}>
    <div className={s.grille}>
      <Champ label="Motif de la fin du contrat"><select required value={v.motif} onChange={mettre('motif')}><option value="">Choisir…</option>{Object.entries(data.motifs).map(([k,t])=><option key={k} value={k}>{t}</option>)}</select></Champ>
      <Champ label="Catégorie du salarié"><select required value={v.categorie} onChange={mettre('categorie')}><option value="">Choisir…</option>{Object.entries(data.categories).map(([k,t])=><option key={k} value={k}>{t}</option>)}</select></Champ>
      <Champ label="Jours de congé non pris"><input required type="number" step="0.01" min="0" max="120" value={v.jours_conge} onChange={mettre('jours_conge')}/></Champ>
      <Champ label="Salaire brut du mois (MAD)"><input required type="number" step="0.01" min="0" value={v.salaire_mensuel} onChange={mettre('salaire_mensuel')}/></Champ></div>
    <p className={s.discret}>{p.jours_conge==null?'Le solde de congés n’est pas suivi dans HisabPro : comptez les jours acquis et non pris.':`Solde proposé : ${p.jours_conge.replace('.',',')} jours, congés approuvés déduits. Le mois commencé compte en entier après six mois de service.`} Un jour de congé est payé 1/26 du salaire du mois.</p>
    {data.faits.motif_dossier&&<p className={s.discret}>Motif noté dans le dossier : {data.faits.motif_dossier}</p>}
    <div className={s.grille}><Champ label="Préavis"><select value={preavis} onChange={e=>setPreavis(e.target.value)}><option value="NON">Fait en entier, ou non dû</option>{legal&&<option value="ENTIER">À payer en entier ({duree(legal)})</option>}<option value="PARTIE">À payer, autre durée</option></select></Champ>
      {preavis==='PARTIE'&&<><Champ label="Préavis à payer : mois"><input required type="number" min="0" max="12" value={v.preavis_mois} onChange={mettre('preavis_mois')}/></Champ>
        <Champ label="Préavis à payer : jours"><input required type="number" min="0" max="30" value={v.preavis_jours} onChange={mettre('preavis_jours')}/></Champ></>}
      {preavis!=='NON'&&v.motif&&!licencie&&<Champ label="Raison du paiement du préavis"><input maxLength={300} value={v.preavis_reference} onChange={mettre('preavis_reference')}/></Champ>}</div>
    {licencie&&<><h3>Licenciement</h3><div className={s.grille}>
        <Champ label="Salaire brut moyen des 12 derniers mois (MAD)"><input required type="number" step="0.01" min="0" value={v.salaire_moyen} onChange={mettre('salaire_moyen')}/></Champ>
        <Champ label="Indemnité convenue, si plus élevée (MAD)"><input type="number" step="0.01" min="0" value={v.licenciement_convenu} onChange={mettre('licenciement_convenu')}/></Champ></div>
      <p className={s.discret}>{x.bulletins_retenus?`Moyenne calculée sur ${pluriel(x.bulletins_retenus,'bulletin')} de paie.`:'Aucun bulletin des 12 derniers mois dans HisabPro : c’est le salaire actuel qui est proposé. Vérifiez-le.'}</p>
      <label className={s.coche}><input type="checkbox" checked={v.delegue} onChange={e=>setV(q=>({...q,delegue:e.target.checked}))}/>Délégué des salariés ou représentant syndical (indemnité doublée)</label></>}
    {convenue&&<><h3>{retraite?'Prime de départ à la retraite':'Départ volontaire négocié'}</h3><div className={s.grille}>
        <Champ label={retraite?'Prime prévue (MAD)':'Indemnité convenue (MAD)'}><input required={!retraite} type="number" step="0.01" min="0" value={v.indemnite_convenue} onChange={mettre('indemnite_convenue')}/></Champ>
        {avecPrime&&<><Champ label="Accord, contrat ou convention (référence)"><input required maxLength={300} value={v.indemnite_reference} onChange={mettre('indemnite_reference')}/></Champ>
          <Champ label="Montant non soumis à la CNSS, au plus (MAD)"><input required type="number" step="0.01" min="0" value={v.plafond_cnss} onChange={mettre('plafond_cnss')}/></Champ></>}</div>
      {avecPrime&&<p className={s.discret}>{p.plafond_cnss?`${mad(p.plafond_cnss)} = 2 080 fois le SMIG horaire de l’année.`:'Calculez 2 080 fois le SMIG horaire de l’année.'} Dans l’agriculture : 260 fois le SMAG journalier. À vérifier avec votre comptable ou la CNSS.</p>}
      {retraite&&avecPrime&&<><label className={s.coche}><input type="checkbox" checked={etale} onChange={e=>setEtale(e.target.checked)}/>Mon comptable a calculé l’impôt de la prime étalé sur quatre ans</label>
        {etale&&<><div className={s.grille}><Champ label="Impôt de la prime (MAD)"><input required type="number" step="0.01" min="0" value={v.ir_etale} onChange={mettre('ir_etale')}/></Champ>
          <Champ label="Calcul fourni par"><input required maxLength={300} value={v.ir_etale_reference} onChange={mettre('ir_etale_reference')}/></Champ></div>
          <p className={s.discret}>Cet impôt s’ajoute à celui des salaires de l’année. Les cotisations retenues sur la prime sont déjà déduites des salaires : elles ne doivent pas être déduites une seconde fois.</p></>}</>}</>}
    {avecDommages&&<div className={s.grille}>
      <Champ label="Accord ou décision"><select value={v.accord} onChange={mettre('accord')}>{Object.entries(data.accords).map(([k,t])=><option key={k} value={k}>{t}</option>)}</select></Champ>
      {v.accord!=='AUCUN'&&<><Champ label="Référence de l’accord ou de la décision"><input required maxLength={300} value={v.reference_accord} onChange={mettre('reference_accord')}/></Champ>
        <Champ label="Dommages et intérêts fixés (MAD)"><input type="number" step="0.01" min="0" value={v.dommages} onChange={mettre('dommages')}/></Champ></>}</div>}
    <Erreur message={calcul.erreur}/>
    {calcul.r&&<div role="status" aria-label="Calcul des indemnités">{calcul.r.erreurs.map(e=><p className={s.erreur} key={e}>{e}</p>)}<Montants r={calcul.r}/></div>}
  </Formulaire>
}

function Decision({type,f,onFermer,onFini}){
  const [motif,setMotif]=useState(''),oui=type==='approuver'
  return <Formulaire titre={oui?'Approuver les indemnités':'Annuler les indemnités'} libelle={oui?'Approuver':'Confirmer l’annulation'} onFermer={onFermer} onEnvoyer={async()=>{await api.deciderFinContrat(f.id,type,{motif,revision:f.revision});onFini()}}>
    <p>{oui?`${mad(f.resultat.total)} seront ajoutés au bulletin du mois de sortie.`:'Les montants ne seront pas ajoutés au bulletin. Vous pourrez préparer un nouveau calcul.'}</p>
    <Champ label="Motif de la décision"><input required maxLength={500} value={motif} onChange={e=>setMotif(e.target.value)}/></Champ></Formulaire>
}
