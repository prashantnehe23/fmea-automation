package main

import (
	"database/sql"
	"net/http"
	"os"
	"os/exec"
)

type Repo struct {
	db *sql.DB
}

func (r *Repo) Find(id string) {
	r.db.Query("SELECT * FROM users WHERE id = " + id)
}

type Service struct {
	repo *Repo
}

func (s *Service) Get(id string) {
	s.repo.Find(id)
}

type Server struct {
	svc *Service
}

func (h *Server) getUser(w http.ResponseWriter, req *http.Request) {
	h.svc.Get(req.URL.Query().Get("id"))
}

func export(w http.ResponseWriter, req *http.Request) {
	os.WriteFile("/tmp/out", []byte("x"), 0600)
	exec.Command("tar", "cf", "/tmp/out.tar", "/tmp/out").Run()
}

func main() {
	srv := &Server{}
	mux := http.NewServeMux()
	mux.HandleFunc("GET /users/{id}", srv.getUser)
	http.HandleFunc("/export", export)
	http.ListenAndServe(":8080", mux)
}
