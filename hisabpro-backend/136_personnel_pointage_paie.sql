-- Pointage mensuel, heures supplémentaires et prime d'ancienneté (lot 988). Additive et rejouable, après 135.
-- À exécuter avec le rôle de migration, après sauvegarde.
BEGIN;
DO $$ BEGIN
 IF to_regclass('public.personnel_absences') IS NULL THEN RAISE EXCEPTION 'Installer135 avant136' USING ERRCODE='23514';END IF;
END $$;
CREATE TABLE IF NOT EXISTS public.personnel_pointages (
 id bigserial PRIMARY KEY,
 societe_id integer NOT NULL REFERENCES public.societes(id),
 employe_id integer NOT NULL,
 periode date NOT NULL CHECK(isfinite(periode) AND extract(day FROM periode)=1),
 jours jsonb NOT NULL CHECK(jsonb_typeof(jours)='array'),
 mode_heures varchar(8) NOT NULL CHECK(mode_heures IN ('POINTAGE','MANUEL')),
 hs_jour numeric(6,2) NOT NULL DEFAULT 0 CHECK(hs_jour BETWEEN 0 AND 744),
 hs_nuit numeric(6,2) NOT NULL DEFAULT 0 CHECK(hs_nuit BETWEEN 0 AND 744),
 hs_repos_jour numeric(6,2) NOT NULL DEFAULT 0 CHECK(hs_repos_jour BETWEEN 0 AND 744),
 hs_repos_nuit numeric(6,2) NOT NULL DEFAULT 0 CHECK(hs_repos_nuit BETWEEN 0 AND 744),
 heures_ferie numeric(6,2) NOT NULL DEFAULT 0 CHECK(heures_ferie BETWEEN 0 AND 744),
 note varchar(500),
 revision integer NOT NULL DEFAULT 1 CHECK(revision>0),
 statut varchar(10) NOT NULL DEFAULT 'BROUILLON' CHECK(statut IN ('BROUILLON','APPROUVE','ANNULE')),
 prepare_par integer NOT NULL REFERENCES public.utilisateurs(id),
 cree_at timestamp NOT NULL DEFAULT clock_timestamp(),
 modifie_at timestamp NOT NULL DEFAULT clock_timestamp(),
 decision_par integer REFERENCES public.utilisateurs(id),
 decision_at timestamp,
 motif_decision varchar(500),
 FOREIGN KEY(employe_id,societe_id) REFERENCES public.employes(id,societe_id),
 CHECK((statut='BROUILLON')=(decision_par IS NULL) AND (decision_par IS NULL)=(decision_at IS NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_personnel_pointages_actif ON public.personnel_pointages(societe_id,employe_id,periode) WHERE statut IN ('BROUILLON','APPROUVE');
CREATE INDEX IF NOT EXISTS ix_personnel_pointages_periode ON public.personnel_pointages(societe_id,periode,employe_id);
-- employe_id vide = réglage de la société ; renseigné = cas particulier d'un salarié pour l'ancienneté.
CREATE TABLE IF NOT EXISTS public.paie_reglages_temps (
 id bigserial PRIMARY KEY,
 societe_id integer NOT NULL REFERENCES public.societes(id),
 employe_id integer,
 a_partir_de date NOT NULL CHECK(isfinite(a_partir_de) AND extract(day FROM a_partir_de)=1),
 anciennete boolean NOT NULL,
 date_anciennete date CHECK(isfinite(date_anciennete)),
 heures_semaine numeric(4,2) CHECK(heures_semaine BETWEEN 1 AND 60),
 heures_annuelles numeric(6,2) CHECK(heures_annuelles BETWEEN 52 AND 2496),
 jour_repos smallint CHECK(jour_repos BETWEEN 1 AND 7),
 agricole boolean,
 heure_debut time,
 heure_fin time,
 motif varchar(500) NOT NULL CHECK(length(btrim(motif))>0),
 auteur_id integer NOT NULL REFERENCES public.utilisateurs(id),
 cree_at timestamp NOT NULL DEFAULT clock_timestamp(),
 FOREIGN KEY(employe_id,societe_id) REFERENCES public.employes(id,societe_id),
 CHECK(CASE WHEN employe_id IS NULL
  THEN date_anciennete IS NULL AND heures_semaine IS NOT NULL AND heures_annuelles IS NOT NULL AND jour_repos IS NOT NULL AND agricole IS NOT NULL AND (heure_debut IS NULL)=(heure_fin IS NULL)
  ELSE heures_semaine IS NULL AND heures_annuelles IS NULL AND jour_repos IS NULL AND agricole IS NULL AND heure_debut IS NULL AND heure_fin IS NULL END)
);
CREATE INDEX IF NOT EXISTS ix_paie_reglages_temps ON public.paie_reglages_temps(societe_id,employe_id,a_partir_de,id);
CREATE OR REPLACE FUNCTION public.hisabpro_personnel_pointage136() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog,public,pg_temp AS $$
BEGIN
 IF TG_OP IN ('DELETE','TRUNCATE') OR TG_TABLE_NAME='paie_reglages_temps' THEN
  RAISE EXCEPTION 'Conserver l historique du pointage ; annuler ou ajouter un réglage' USING ERRCODE='23514';END IF;
 IF (NEW.id,NEW.societe_id,NEW.employe_id,NEW.periode,NEW.cree_at) IS DISTINCT FROM (OLD.id,OLD.societe_id,OLD.employe_id,OLD.periode,OLD.cree_at) THEN
  RAISE EXCEPTION 'Identité du pointage figée' USING ERRCODE='23514';END IF;
 IF OLD.statut='BROUILLON' AND NEW.statut='BROUILLON' THEN
  IF NEW.revision<>OLD.revision+1 THEN RAISE EXCEPTION 'Révision du pointage périmée' USING ERRCODE='23514';END IF;
  RETURN NEW;END IF;
 IF NOT ((OLD.statut='BROUILLON' AND NEW.statut IN ('APPROUVE','ANNULE')) OR (OLD.statut='APPROUVE' AND NEW.statut='ANNULE')) THEN
  RAISE EXCEPTION 'Pointage déjà traité' USING ERRCODE='23514';END IF;
 IF (NEW.jours,NEW.mode_heures,NEW.hs_jour,NEW.hs_nuit,NEW.hs_repos_jour,NEW.hs_repos_nuit,NEW.heures_ferie,NEW.note,NEW.revision,NEW.prepare_par,NEW.modifie_at)
    IS DISTINCT FROM (OLD.jours,OLD.mode_heures,OLD.hs_jour,OLD.hs_nuit,OLD.hs_repos_jour,OLD.hs_repos_nuit,OLD.heures_ferie,OLD.note,OLD.revision,OLD.prepare_par,OLD.modifie_at) THEN
  RAISE EXCEPTION 'Pointage figé : annuler et ressaisir' USING ERRCODE='23514';END IF;
 RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS trg_personnel_pointages136 ON public.personnel_pointages;
CREATE TRIGGER trg_personnel_pointages136 BEFORE UPDATE OR DELETE ON public.personnel_pointages FOR EACH ROW EXECUTE FUNCTION public.hisabpro_personnel_pointage136();
DROP TRIGGER IF EXISTS trg_personnel_pointages136_truncate ON public.personnel_pointages;
CREATE TRIGGER trg_personnel_pointages136_truncate BEFORE TRUNCATE ON public.personnel_pointages FOR EACH STATEMENT EXECUTE FUNCTION public.hisabpro_personnel_pointage136();
DROP TRIGGER IF EXISTS trg_paie_reglages_temps136 ON public.paie_reglages_temps;
CREATE TRIGGER trg_paie_reglages_temps136 BEFORE UPDATE OR DELETE ON public.paie_reglages_temps FOR EACH ROW EXECUTE FUNCTION public.hisabpro_personnel_pointage136();
DROP TRIGGER IF EXISTS trg_paie_reglages_temps136_truncate ON public.paie_reglages_temps;
CREATE TRIGGER trg_paie_reglages_temps136_truncate BEFORE TRUNCATE ON public.paie_reglages_temps FOR EACH STATEMENT EXECUTE FUNCTION public.hisabpro_personnel_pointage136();
REVOKE ALL ON public.personnel_pointages,public.paie_reglages_temps FROM PUBLIC;
DO $$ BEGIN
 IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='hisabpro') THEN
  GRANT SELECT,INSERT ON public.personnel_pointages,public.paie_reglages_temps TO hisabpro;
  GRANT UPDATE(jours,mode_heures,hs_jour,hs_nuit,hs_repos_jour,hs_repos_nuit,heures_ferie,note,revision,prepare_par,modifie_at,statut,decision_par,decision_at,motif_decision) ON public.personnel_pointages TO hisabpro;
  GRANT USAGE,SELECT ON SEQUENCE public.personnel_pointages_id_seq,public.paie_reglages_temps_id_seq TO hisabpro;
 END IF;
END $$;
COMMIT;
