-- Fiche salarié complétée et trace des documents RH (lot 986). Additive et rejouable, après 107.
-- Les valeurs arrivent par les demandes approuvées du workflow Personnel ; aucune donnée n'est reprise ou déduite.
-- À exécuter avec le rôle de migration, après sauvegarde.
BEGIN;
DO $$ BEGIN
 IF to_regclass('public.personnel_demandes_details') IS NULL THEN RAISE EXCEPTION 'Installer107 avant134' USING ERRCODE='23514';END IF;
END $$;
CREATE TABLE IF NOT EXISTS public.personnel_fiches (
 employe_id integer NOT NULL,
 societe_id integer NOT NULL,
 civilite varchar(3) CHECK(civilite IS NULL OR civilite IN ('M','MME')),
 cin varchar(20),
 date_naissance date CHECK(date_naissance IS NULL OR isfinite(date_naissance)),
 lieu_naissance varchar(120),
 nationalite varchar(80),
 adresse varchar(300),
 ville varchar(100),
 service varchar(120),
 categorie varchar(80),
 qualification varchar(120),
 modifie_at timestamp NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(employe_id,societe_id),
 FOREIGN KEY(employe_id,societe_id) REFERENCES public.employes(id,societe_id)
);
CREATE INDEX IF NOT EXISTS ix_personnel_fiches_service ON public.personnel_fiches(societe_id,service);
REVOKE ALL ON public.personnel_fiches FROM PUBLIC;
DO $$ BEGIN
 IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='hisabpro') THEN
  GRANT SELECT,INSERT,UPDATE ON public.personnel_fiches TO hisabpro;
 END IF;
END $$;
COMMIT;
