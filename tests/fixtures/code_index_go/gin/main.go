package main

import (
	"database/sql"

	"github.com/gin-gonic/gin"
)

type Store struct {
	db *sql.DB
}

func (s *Store) Save(name string) {
	s.db.Exec("INSERT INTO items VALUES ('" + name + "')")
}

type Handler struct {
	store *Store
}

func (h *Handler) create(c *gin.Context) {
	h.store.Save(c.Query("name"))
}

func health(c *gin.Context) {
	c.String(200, "ok")
}

func main() {
	h := &Handler{}
	r := gin.Default()
	api := r.Group("/api")
	v1 := api.Group("/v1")
	v1.POST("/items", h.create)
	r.GET("/health", health)
	r.Run()
}
