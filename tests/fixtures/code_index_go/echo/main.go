package main

import (
	"github.com/labstack/echo/v4"
)

type Notes struct{}

func (n Notes) list(c echo.Context) error {
	return c.JSON(200, "[]")
}

func remove(c echo.Context) error {
	return c.NoContent(204)
}

func main() {
	e := echo.New()
	n := Notes{}
	g := e.Group("/notes")
	g.GET("", n.list)
	g.DELETE("/:id", remove)
	e.Logger.Fatal(e.Start(":1323"))
}
