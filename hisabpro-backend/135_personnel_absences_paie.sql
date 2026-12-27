-- Congés et absences du Personnel protégé, reliés à la paie (lot 987). Additive et rejouable, après 107.
-- L'ancien registre grh_absences (081) reste intact et n'est ni repris ni interprété.
-- À exécuter avec le rôle de migration, après sauvegarde.
BEGIN;
DO $$ BEGIN
 IF to_regclass('public.personnel_demandes_details') IS NULL THEN RAISE EXCEPTION 'Installer107 avant135' USING ERRCODE='23514';END IF;
END $$;
CREATE TABLE IF NOT EXISTS public.personnel_absences (
 id bigserial PRIMARY KEY,
 societe_id integer NOT NULL REFERENCES public.societes(id),
 employe_id integer NOT NULL,
 type_absence varchar(30) NOT NULL CHECK(type_absence IN ('CONGE_PAYE','CONGE_SANS_SOLDE','ABSENCE_NON_JUSTIFIEE','MALADIE','ACCIDENT_TRAVAIL','MATERNITE','NAISSANCE','EVENEMENT_FAMILIAL','AUTRE')),
 remuneree boolean NOT NULL,
 date_debut date NOT NULL CHECK(isfinite(date_debut)),
 date_fin date NOT NULL CHECK(isfinite(date_fin)),
 demi_journee boolean NOT NULL DEFAULT false,
 jour_repos smallint NOT NULL DEFAULT 7 CHECK(jour_repos BETWEEN 1 AND 7),
 jours_feries date[] NOT NULL DEFAULT '{}',
 jours numeric(5,1) NOT NULL CHECK(jours>0),
 motif varchar(500) NOT NULL CHECK(length(btrim(motif))>0),
 statut varchar(10) NOT NULL DEFAULT 'DEMANDE' CHECK(statut IN ('DEMANDE','APPROUVE','REFUSE','ANNULE')),
 prepare_par integer NOT NULL REFERENCES public.utilisateurs(id),
 cree_at timestamp NOT NULL DEFAULT clock_timestamp(),
 decision_par integer REFERENCES public.utilisateurs(id),
 decision_at timestamp,
 motif_decision varchar(500),
 FOREIGN KEY(employe_id,societe_id) REFERENCES public.employes(id,societe_id),
 CHECK(date_fin>=date_debut),
 CHECK(NOT demi_journee OR date_debut=date_fin),
 CHECK(type_absence<>'CONGE_PAYE' OR remuneree),
 CHECK(type_absence NOT IN ('CONGE_SANS_SOLDE','ABSENCE_NON_JUSTIFIEE') OR NOT remuneree),
 CHECK((statut='DEMANDE')=(decision_par IS NULL) AND (decision_par IS NULL)=(decision_at IS NULL))
);
CREATE INDEX IF NOT EXISTS ix_personnel_absences_salarie ON public.personnel_absences(societe_id,employe_id,date_debut);
CREATE TABLE IF NOT EXISTS public.personnel_conges_departs (
 id bigserial PRIMARY KEY,
 societe_id integer NOT NULL REFERENCES public.societes(id),
 employe_id integer NOT NULL,
 date_reference date NOT NULL CHECK(isfinite(date_reference)),
 solde numeric(5,1) NOT NULL CHECK(solde BETWEEN -60 AND 200),
 motif varchar(500) NOT NULL CHECK(length(btrim(motif))>0),
 auteur_id integer NOT NULL REFERENCES public.utilisateurs(id),
 cree_at timestamp NOT NULL DEFAULT clock_timestamp(),
 FOREIGN KEY(employe_id,societe_id) REFERENCES public.employes(id,societe_id)
);
CREATE INDEX IF NOT EXISTS ix_personnel_conges_departs ON public.personnel_conges_departs(societe_id,employe_id,id);
CREATE OR REPLACE FUNCTION public.hisabpro_personnel_absences135() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog,public,pg_temp AS $$
BEGIN
 IF TG_OP IN ('DELETE','TRUNCATE') OR TG_TABLE_NAME='personnel_conges_departs' THEN
  RAISE EXCEPTION 'Conserver l historique des absences ; annuler avec un motif' USING ERRCODE='23514';END IF;
 IF (NEW.id,NEW.societe_id,NEW.employe_id,NEW.type_absence,NEW.remuneree,NEW.date_debut,NEW.date_fin,NEW.demi_journee,NEW.jour_repos,NEW.jours_feries,NEW.jours,NEW.motif,NEW.prepare_par,NEW.cree_at)
    IS DISTINCT FROM (OLD.id,OLD.societe_id,OLD.employe_id,OLD.type_absence,OLD.remuneree,OLD.date_debut,OLD.date_fin,OLD.demi_journee,OLD.jour_repos,OLD.jours_feries,OLD.jours,OLD.motif,OLD.prepare_par,OLD.cree_at) THEN
  RAISE EXCEPTION 'Absence figée : annuler et ressaisir' USING ERRCODE='23514';END IF;
 IF NOT ((OLD.statut='DEMANDE' AND NEW.statut IN ('APPROUVE','REFUSE','ANNULE')) OR (OLD.statut='APPROUVE' AND NEW.statut='ANNULE')) THEN
  RAISE EXCEPTION 'Absence déjà traitée' USING ERRCODE='23514';END IF;
 RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS trg_personnel_absences135 ON public.personnel_absences;
CREATE TRIGGER trg_personnel_absences135 BEFORE UPDATE OR DELETE ON public.personnel_absences FOR EACH ROW EXECUTE FUNCTION public.hisabpro_personnel_absences135();
DROP TRIGGER IF EXISTS trg_personnel_absences135_truncate ON public.personnel_absences;
CREATE TRIGGER trg_personnel_absences135_truncate BEFORE TRUNCATE ON public.personnel_absences FOR EACH STATEMENT EXECUTE FUNCTION public.hisabpro_personnel_absences135();
DROP TRIGGER IF EXISTS trg_personnel_departs135 ON public.personnel_conges_departs;
CREATE TRIGGER trg_personnel_departs135 BEFORE UPDATE OR DELETE ON public.personnel_conges_departs FOR EACH ROW EXECUTE FUNCTION public.hisabpro_personnel_absences135();
DROP TRIGGER IF EXISTS trg_personnel_departs135_truncate ON public.personnel_conges_departs;
CREATE TRIGGER trg_personnel_departs135_truncate BEFORE TRUNCATE ON public.personnel_conges_departs FOR EACH STATEMENT EXECUTE FUNCTION public.hisabpro_personnel_absences135();
REVOKE ALL ON public.personnel_absences,public.personnel_conges_departs FROM PUBLIC;
DO $$ BEGIN
 IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='hisabpro') THEN
  GRANT SELECT,INSERT ON public.personnel_absences,public.personnel_conges_departs TO hisabpro;
  GRANT UPDATE(statut,decision_par,decision_at,motif_decision) ON public.personnel_absences TO hisabpro;
  GRANT USAGE,SELECT ON SEQUENCE public.personnel_absences_id_seq,public.personnel_conges_departs_id_seq TO hisabpro;
 END IF;
END $$;
COMMIT;
