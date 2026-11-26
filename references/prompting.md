# Prompting Examples

## Website hero

Set `--asset-type "landing page hero"` and describe the main subject in `--prompt`. Add `--composition "wide framing with negative space for page copy"` when the site overlays text. Use `--text` only if the words belong inside the image. For existing SVG icons or native project graphics, prefer editing the original format when it fits the request.

## Product photo edit

Pass `--image product.png` followed by any visual references. For example, use `--prompt "Image 1 is the edit target. Image 2 is a lighting reference. Replace the backdrop in Image 1 with a warm sunset gradient."` and `--constraints "Preserve the product shape, edges, and label text."`.

## New image from references

Describe the intended result and the role of each source. For example, `--prompt "Create a new packaging concept for a ceramic mug. Image 1 is a material reference. Image 2 is a composition reference."`. Match the numbered roles to the order of the `--image` flags.

## Review before delivery

Inspect small text and important edges at full size. On an edit, compare preserved regions against the source. For a cutout, verify a PNG or WebP has usable transparency, including around fine edges. Keep each follow-up focused on the defect you saw and repeat the constraints that already match the request.
