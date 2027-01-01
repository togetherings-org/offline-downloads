// Offline downloads: the theme, the language, and the parts of the pages that change by themselves (USB sticks, and the
// shared files). Written for old phones' browsers too. Without scripts, everything but the shared files still works.
(function () {
  "use strict";
  var root = document.documentElement;
  var device = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : { matches: false };
  var chosen = null;

  // The box's menu (Front Desk) calls this when someone changes the theme: "light", "dark", or "auto".
  window.setPageTheme = function (theme) {
    chosen = theme;
    root.setAttribute("data-theme", theme === "dark" || (theme !== "light" && device.matches) ? "dark" : "light");
  };
  function kept(key) { try { return window.localStorage.getItem(key); } catch (e) { return null; } }
  function keep(key, value) { try { window.localStorage.setItem(key, value); } catch (e) { /* private mode */ } }
  // Before anything is drawn, so a dark page doesn't flash white.
  window.setPageTheme(kept("front-desk-theme"));
  if (device.addEventListener) device.addEventListener("change", function () { window.setPageTheme(chosen); });

  // The language: what someone chose on these pages, or the browser's.
  function speak(language) {
    root.lang = language;
    var title = root.getAttribute("data-title-" + language);
    if (title) document.title = title;
  }
  speak(kept("offline-downloads-language") || (/^fr/i.test(navigator.language || "") ? "fr" : "en"));
  function words(en, fr) { return root.lang === "fr" ? fr : en; }

  // A list that the web server gives as JSON (null: there's none).
  function list(address, then) {
    var ask = new XMLHttpRequest();
    ask.open("GET", address);
    ask.onload = function () {
      var found = null;
      try { found = ask.status === 200 ? JSON.parse(ask.responseText) : null; } catch (e) { /* not a list */ }
      then(found, ask.status);
    };
    ask.onerror = function () { then(null, 0); };
    ask.send();
  }

  // The same, from a public folder in Nextcloud, which answers in XML.
  function cloud(address, then) {
    var ask = new XMLHttpRequest(), dav = "DAV:";
    ask.open("PROPFIND", address);
    ask.setRequestHeader("Depth", "1");
    ask.setRequestHeader("X-Requested-With", "XMLHttpRequest"); // without it, Nextcloud asks people to sign in
    ask.onload = function () {
      if (ask.status !== 207 || !ask.responseXML) { then(null, ask.status); return; }
      var all = ask.responseXML.getElementsByTagNameNS(dav, "response"), found = [], i, path, size;
      for (i = 0; i < all.length; i++) {
        path = all[i].getElementsByTagNameNS(dav, "href")[0].textContent.replace(/\/$/, "");
        size = all[i].getElementsByTagNameNS(dav, "getcontentlength")[0];
        // The first one is the folder itself.
        if (i) found.push({
          name: decodeURIComponent(path.slice(path.lastIndexOf("/") + 1)),
          type: all[i].getElementsByTagNameNS(dav, "collection").length ? "directory" : "file",
          size: size ? Number(size.textContent) : 0
        });
      }
      then(found, 200);
    };
    ask.onerror = function () { then(null, 0); };
    ask.send();
  }

  function size(bytes) {
    var units = words(["GB", "MB", "KB"], ["Go", "Mo", "Ko"]), number, unit;
    if (bytes >= 1e9) { number = bytes / 1e9; unit = units[0]; }
    else if (bytes >= 1e6) { number = bytes / 1e6; unit = units[1]; }
    else { number = Math.max(1, Math.round(bytes / 1e3)); unit = units[2]; }
    if (unit !== units[2]) number = number < 10 ? number.toFixed(1) : Math.round(number);
    return String(number).replace(".", words(".", ",")) + "\u00a0" + unit;
  }

  var PICTURES = { // outlines, drawn with the text's color
    directory: "M3 7a2 2 0 0 1 2-2h5l2 2.500h7a2 2 0 0 1 2 2V17a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z",
    file: "M6 3h8l4 4v14H6zM14 3v4h4"
  };
  function picture(type) {
    var svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"), path = document.createElementNS(svg.namespaceURI, "path");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    path.setAttribute("d", PICTURES[type]);
    path.setAttribute("fill", type === "directory" ? "currentColor" : "none");
    path.setAttribute("stroke", "currentColor");
    path.setAttribute("stroke-width", "1.800");
    path.setAttribute("stroke-linejoin", "round");
    svg.appendChild(path);
    return svg;
  }
  function add(parent, tag, text, name) {
    var element = document.createElement(tag);
    if (text) element.textContent = text; // never as HTML: names come from people
    if (name) element.className = name;
    parent.appendChild(element);
    return element;
  }

  // The shared files: one folder at a time. Which one is in the address, so Back works: /downloads/files#/Posters.
  function sharedFiles(place) {
    var base = place.getAttribute("data-folder"), isCloud = place.getAttribute("data-from") === "nextcloud";
    var asked = 0, drawn = false;
    function parts() {
      var found = [];
      location.hash.replace(/^#\/?/, "").split("/").forEach(function (part) {
        try { part = decodeURIComponent(part); } catch (e) { /* not ours */ }
        if (part && part !== "." && part !== "..") found.push(part);
      });
      return found;
    }
    function address(names) { return names.map(encodeURIComponent).join("/"); }
    function draw() {
      var here = parts(), mine = ++asked;
      (isCloud ? cloud : list)(base + address(here) + (here.length ? "/" : ""), function (found, status) {
        if (mine !== asked) return; // someone has opened another folder since
        place.textContent = "";
        if (here.length) {
          var trail = add(place, "p", "", "trail");
          add(trail, "a", words("All files", "Tous les fichiers")).href = "#/";
          here.forEach(function (name, i) {
            if (i < here.length - 1) add(trail, "a", name).href = "#/" + address(here.slice(0, i + 1));
            else add(trail, "span", name).setAttribute("aria-current", "page");
          });
        }
        if (!found) {
          add(place, "p", status === 404 ? words("This folder isn't here any more.", "Ce dossier n'est plus ici.")
            : words("The files can't be shown right now. Try again in a few minutes.",
              "Les fichiers ne peuvent pas être affichés pour le moment. Réessayez dans quelques minutes.")).setAttribute("role", "alert");
          return;
        }
        found = found.filter(function (one) { return one.name.charAt(0) !== "." && PICTURES[one.type]; });
        found.sort(function (a, b) {
          if (a.type !== b.type) return a.type === "directory" ? -1 : 1;
          return a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: "base" });
        });
        if (!found.length) { add(place, "p", words("There's nothing here yet.", "Il n'y a encore rien ici.")); return; }
        var ul = add(place, "ul", "", "folder");
        found.forEach(function (one) {
          var link = add(add(ul, "li"), "a");
          link.appendChild(picture(one.type));
          add(link, "span", one.name, "name");
          if (one.type === "directory") { link.href = "#/" + address(here.concat(one.name)); return; }
          add(link, "span", size(one.size), "size");
          link.href = base + address(here.concat(one.name));
          link.setAttribute("download", one.name);
        });
        // After opening a folder, people who use a keyboard or a screen reader start at the top of it.
        if (drawn) { window.scrollTo(0, 0); document.getElementById("main").focus(); }
        drawn = true;
      });
    }
    window.addEventListener("hashchange", draw);
    redraw = draw;
    draw();
  }
  var redraw = null;

  document.addEventListener("DOMContentLoaded", function () {
    Array.prototype.forEach.call(document.querySelectorAll(".language"), function (button) {
      button.hidden = false;
      button.addEventListener("click", function () {
        keep("offline-downloads-language", button.getAttribute("data-language"));
        speak(button.getAttribute("data-language"));
        if (redraw) redraw();
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll(".address"), function (place) {
      place.textContent = location.protocol + "//" + location.host + location.pathname;
    });
    // On a computer, the part for computers comes first.
    var computer = document.getElementById("computer");
    if (computer && !/Android|iPhone|iPad|Mobile/i.test(navigator.userAgent)) computer.parentNode.insertBefore(computer, document.querySelector("section"));
    // The USB stick's card shows only while one is plugged in.
    var usb = document.getElementById("usb");
    if (usb) list("/downloads/usb-sticks/", function (found) {
      usb.hidden = !(found && found.some(function (one) { return /^USB\d+$/.test(one.name); }));
    });
    var files = document.getElementById("files");
    if (files) sharedFiles(files);
  });
})();
