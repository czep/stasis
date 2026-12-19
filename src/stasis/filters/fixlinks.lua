-- fixlinks.lua
-- For production builds, prepend the site's base url (LINK_PREFIX) to
-- root-relative link and image targets such as "/about/" or "/img/x.png".
-- Everything else is left alone: absolute urls ("https://..."),
-- protocol-relative urls ("//cdn..."), anchors ("#top"), "mailto:" links,
-- relative paths ("other.html") and empty targets.
-- see: https://stackoverflow.com/questions/48569597/

function fix_path (path)
  if path:sub(1, 1) == "/" and path:sub(2, 2) ~= "/" then
    return (os.getenv('LINK_PREFIX') or '') .. path
  end
  return path
end

function Link (element)
  element.target = fix_path(element.target)
  return element
end

function Image (element)
  element.src = fix_path(element.src)
  return element
end
