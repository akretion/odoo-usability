Small usability improvements on MRP:

* order by id desc

* show field date_start and date_finished on mrp.production form view

* show more fields on stock move form

* show bom type in tree view + add group by

* complete Manufacturing Order report with unvailable products

* improve smart button from products to BoMs (display BoM form if only one instead of displaying a list of one)

* track the product, the bill of materials and the lot/serial number of manufacturing orders (the quantity to produce is already tracked by mrp)

* log in the chatter of manufacturing orders the changes of their components (product and quantity): added and removed components, replaced products, updated quantities or units of measure. All the changes made by one operation are gathered in a single note. The quantities moved by the production itself (consumption, backorders) are not logged.
