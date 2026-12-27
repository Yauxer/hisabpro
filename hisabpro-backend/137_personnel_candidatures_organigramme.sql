-- Candidatures, organigramme et photo du salarié (lot 989). Additive et rejouable, après 136.
-- À exécuter avec le rôle de migration, après sauvegarde.
BEGIN;
DO $$ BEGIN
 IF to_regclass('public.personnel_pointages') IS NULL OR to_regclass('public.personnel_coffre_politiques') IS NULL THEN
  RAISE EXCEPTION 'Installer111 et136 avant137' USING ERRCODE='23514';END IF;
END $$;
CREATE TABLE IF NOT EXISTS public.personnel_photos (
 employe_id integer NOT NULL,
 societe_id integer NOT NULL,
 image bytea NOT NULL CHECK(octet_length(image) BETWEEN 100 AND 200000),
 modifie_par integer NOT NULL REFERENCES public.utilisateurs(id),
 modifie_at timestamp NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(employe_id,societe_id),
 FOREIGN KEY(employe_id,societe_id) REFERENCES public.personnel_dossiers(employe_id,societe_id)
);
CREATE TABLE IF NOT EXISTS public.personnel_organigramme (
 employe_id integer NOT NULL,
 societe_id integer NOT NULL,
 responsable_id integer NOT NULL CHECK(responsable_id<>employe_id),
 modifie_par integer NOT NULL REFERENCES public.utilisateurs(id),
 modifie_at timestamp NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(employe_id,societe_id),
 FOREIGN KEY(employe_id,societe_id) REFERENCES public.personnel_dossiers(employe_id,societe_id),
 FOREIGN KEY(responsable_id,societe_id) REFERENCES public.personnel_dossiers(employe_id,societe_id)
);
CREATE INDEX IF NOT EXISTS ix_personnel_organigramme_responsable ON public.personnel_organigramme(societe_id,responsable_id);
-- Une candidature se supprime vraiment : données personnelles à ne pas garder au-delà du nécessaire (loi 09-08).
CREATE TABLE IF NOT EXISTS public.personnel_candidatures (
 id bigserial PRIMARY KEY,
 societe_id integer NOT NULL REFERENCES public.societes(id),
 nom varchar(150) NOT NULL CHECK(length(btrim(nom))>0),
 poste varchar(150) NOT NULL CHECK(length(btrim(poste))>0),
 email varchar(254),
 telephone varchar(50),
 adresse varchar(300),
 niveau_etudes varchar(120),
 formation varchar(2000),
 experience varchar(2000),
 note varchar(2000),
 date_candidature date NOT NULL CHECK(isfinite(date_candidature)),
 conserver_jusqu_au date NOT NULL CHECK(isfinite(conserver_jusqu_au)),
 information_confirmee boolean NOT NULL CHECK(information_confirmee),
 statut varchar(10) NOT NULL DEFAULT 'RECUE' CHECK(statut IN ('RECUE','ENTRETIEN','RETENUE','REFUSEE','EMBAUCHEE')),
 employe_id integer,
 revision integer NOT NULL DEFAULT 1 CHECK(revision>0),
 cree_par integer NOT NULL REFERENCES public.utilisateurs(id),
 cree_at timestamp NOT NULL DEFAULT clock_timestamp(),
 modifie_par integer NOT NULL REFERENCES public.utilisateurs(id),
 modifie_at timestamp NOT NULL DEFAULT clock_timestamp(),
 UNIQUE(id,societe_id),
 FOREIGN KEY(employe_id,societe_id) REFERENCES public.personnel_dossiers(employe_id,societe_id),
 CHECK(conserver_jusqu_au>=date_candidature),
 CHECK((statut='EMBAUCHEE')=(employe_id IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS ix_personnel_candidatures_liste ON public.personnel_candidatures(societe_id,statut,date_candidature,id);
CREATE TABLE IF NOT EXISTS public.personnel_candidatures_pieces (
 id bigserial PRIMARY KEY,
 societe_id integer NOT NULL,
 candidature_id bigint NOT NULL,
 politique_id bigint NOT NULL,
 categorie varchar(10) NOT NULL CHECK(categorie IN ('cv','lettre','diplome','autre')),
 mime varchar(30) NOT NULL CHECK(mime IN ('application/pdf','image/png','image/jpeg')),
 octets integer NOT NULL CHECK(octets>0 AND octets<=4194304),
 cle_id varchar(64) NOT NULL CHECK(length(btrim(cle_id))>0),
 contenu_chiffre text NOT NULL CHECK(length(contenu_chiffre)>80),
 deposee_par integer NOT NULL REFERENCES public.utilisateurs(id),
 deposee_at timestamp NOT NULL DEFAULT clock_timestamp(),
 FOREIGN KEY(candidature_id,societe_id) REFERENCES public.personnel_candidatures(id,societe_id) ON DELETE CASCADE,
 FOREIGN KEY(politique_id,societe_id) REFERENCES public.personnel_coffre_politiques(id,societe_id)
);
CREATE INDEX IF NOT EXISTS ix_personnel_candidatures_pieces ON public.personnel_candidatures_pieces(societe_id,candidature_id,id);
-- Trace sans aucune donnée du candidat : elle survit à la suppression.
CREATE TABLE IF NOT EXISTS public.personnel_candidatures_journal (
 id bigserial PRIMARY KEY,
 societe_id integer NOT NULL REFERENCES public.societes(id),
 candidature_id bigint NOT NULL,
 action varchar(20) NOT NULL CHECK(action IN ('CREEE','MODIFIEE','SUPPRIMEE','EMBAUCHEE','PIECE_DEPOSEE','PIECE_CONSULTEE','PIECE_SUPPRIMEE')),
 auteur_id integer NOT NULL REFERENCES public.utilisateurs(id),
 cree_at timestamp NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX IF NOT EXISTS ix_personnel_candidatures_journal ON public.personnel_candidatures_journal(societe_id,candidature_id,id);
CREATE OR REPLACE FUNCTION public.hisabpro_personnel_candidature137() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog,public,pg_temp AS $$
BEGIN
 IF TG_TABLE_NAME<>'personnel_candidatures' THEN RAISE EXCEPTION 'Conserver la trace et les pièces sans les modifier' USING ERRCODE='23514';END IF;
 IF OLD.statut='EMBAUCHEE' THEN RAISE EXCEPTION 'Candidature déjà reliée à un salarié' USING ERRCODE='23514';END IF;
 IF NEW.revision<>OLD.revision+1 OR (NEW.id,NEW.societe_id,NEW.cree_par,NEW.cree_at) IS DISTINCT FROM (OLD.id,OLD.societe_id,OLD.cree_par,OLD.cree_at) THEN
  RAISE EXCEPTION 'Candidature périmée' USING ERRCODE='23514';END IF;
 RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS trg_personnel_candidatures137 ON public.personnel_candidatures;
CREATE TRIGGER trg_personnel_candidatures137 BEFORE UPDATE ON public.personnel_candidatures FOR EACH ROW EXECUTE FUNCTION public.hisabpro_personnel_candidature137();
DROP TRIGGER IF EXISTS trg_personnel_candidatures_pieces137 ON public.personnel_candidatures_pieces;
CREATE TRIGGER trg_personnel_candidatures_pieces137 BEFORE UPDATE ON public.personnel_candidatures_pieces FOR EACH ROW EXECUTE FUNCTION public.hisabpro_personnel_candidature137();
DROP TRIGGER IF EXISTS trg_personnel_candidatures_journal137 ON public.personnel_candidatures_journal;
CREATE TRIGGER trg_personnel_candidatures_journal137 BEFORE UPDATE OR DELETE ON public.personnel_candidatures_journal FOR EACH ROW EXECUTE FUNCTION public.hisabpro_personnel_candidature137();
DROP TRIGGER IF EXISTS trg_personnel_candidatures_journal137_truncate ON public.personnel_candidatures_journal;
CREATE TRIGGER trg_personnel_candidatures_journal137_truncate BEFORE TRUNCATE ON public.personnel_candidatures_journal FOR EACH STATEMENT EXECUTE FUNCTION public.hisabpro_personnel_candidature137();
REVOKE ALL ON public.personnel_photos,public.personnel_organigramme,public.personnel_candidatures,public.personnel_candidatures_pieces,public.personnel_candidatures_journal FROM PUBLIC;
DO $$ BEGIN
 IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='hisabpro') THEN
  GRANT SELECT,INSERT,UPDATE,DELETE ON public.personnel_photos,public.personnel_organigramme,public.personnel_candidatures TO hisabpro;
  GRANT SELECT,INSERT,DELETE ON public.personnel_candidatures_pieces TO hisabpro;
  GRANT SELECT,INSERT ON public.personnel_candidatures_journal TO hisabpro;
  GRANT USAGE,SELECT ON SEQUENCE public.personnel_candidatures_id_seq,public.personnel_candidatures_pieces_id_seq,public.personnel_candidatures_journal_id_seq TO hisabpro;
 END IF;
END $$;
COMMIT;
