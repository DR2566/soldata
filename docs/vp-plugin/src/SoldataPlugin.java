package soldata;

import java.awt.Point;
import java.io.File;
import java.util.*;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.*;

import com.vp.plugin.*;
import com.vp.plugin.action.*;
import com.vp.plugin.diagram.*;
import com.vp.plugin.model.*;
import com.vp.plugin.model.factory.IModelElementFactory;

/** Builds the model described by solset_class_diagram.xmi and draws it on one class diagram. */
public class SoldataPlugin implements VPPlugin, VPActionController, VPPluginCommandLineSupport {
    private static final String NAME = "Soldata data model";
    private static File pluginDir;

    /** Top-left corner of each box. VP's auto layout gives poor results here, so positions are fixed. */
    private static final Map<String, int[]> POSITIONS = new HashMap<>();
    static {
        // CCMM and vocabularies along the top
        at("Vocabulary", 190, 40);   at("ResourceType", 520, 40);  at("CCMM", 940, 40);
        at("Creator", 1300, 40);     at("PersonOrOrganization", 1660, 40);
        at("Observatory", 40, 260);  at("Instrument", 390, 260);
        // record and its two branches
        at("Solset", 600, 380);      at("Snapshot", 940, 540);
        at("FieldOfView", 940, 760); at("HelioprojectiveCartesianPoint", 940, 960);
        at("Spase", 190, 540);       at("SpaseParameter", 220, 820);
        at("SpaseWave", 220, 960);
        at("FrequencyWave", 40, 1140);   at("WavelengthWave", 420, 1140);
        at("FrequencyRange", 40, 1280);  at("WavelengthRange", 420, 1280);
        // enumerations in two columns on the right
        String[] enums = {"MeasurementType", "PhenomenonType", "ProviderProcessingLevel", "Keyword",
                "WavelengthUnit", "FrequencyUnit", "PersonOrOrgType", "InstrumentType"};
        for (int i = 0; i < enums.length; i++) at(enums[i], 1360 + (i % 2) * 300, 360 + (i / 2) * 180);
    }
    private static void at(String name, int x, int y) { POSITIONS.put(name, new int[] {x, y}); }

    @Override public void loaded(VPPluginInfo info) { pluginDir = info.getPluginDir(); }
    @Override public void unloaded() { }
    @Override public void update(VPAction action) { }

    @Override public void performAction(VPAction action) { run(); }
    @Override public void invoke(String[] args) {
        try {
            // VP's model is not thread safe, so work on the UI thread as the menu action does
            javax.swing.SwingUtilities.invokeAndWait(this::run);
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
        ApplicationManager.instance().getProjectManager().saveProject();
    }

    private void run() {
        ViewManager view = ApplicationManager.instance().getViewManager();
        try {
            build(new File(pluginDir, "solset_class_diagram.xmi"));
            view.showMessage(NAME + ": diagram created");
        } catch (Exception e) {
            e.printStackTrace();
            view.showMessage(NAME + " failed: " + e);
        }
    }

    private void build(File xmi) throws Exception {
        Document doc = DocumentBuilderFactory.newInstance().newDocumentBuilder().parse(xmi);
        NodeList all = doc.getElementsByTagName("*");
        Map<String, Element> byId = new HashMap<>();
        List<Element> packaged = new ArrayList<>();
        for (int i = 0; i < all.getLength(); i++) {
            Element e = (Element) all.item(i);
            if (e.hasAttribute("xmi:id")) byId.put(e.getAttribute("xmi:id"), e);
            if (e.getTagName().equals("packagedElement")) packaged.add(e);
        }

        IModelElementFactory factory = IModelElementFactory.instance();
        IPackage pkg = factory.createPackage();
        pkg.setName(NAME);
        Map<String, IClass> classes = new LinkedHashMap<>();
        Map<String, Integer> rows = new HashMap<>();

        // classes and enumerations first, so that types can be referenced
        for (Element e : packaged) {
            String type = e.getAttribute("xmi:type");
            if (!type.equals("uml:Class") && !type.equals("uml:Enumeration")) continue;
            IClass c = factory.createClass();
            c.setName(e.getAttribute("name"));
            c.setAbstract("true".equals(e.getAttribute("isAbstract")));
            pkg.addChild(c);
            if (type.equals("uml:Enumeration")) {
                c.addStereotype("enumeration");
                for (Element l : children(e, "ownedLiteral")) {
                    c.createEnumerationLiteral().setName(l.getAttribute("name"));
                    rows.merge(e.getAttribute("xmi:id"), 1, Integer::sum);
                }
            }
            classes.put(e.getAttribute("xmi:id"), c);
        }

        for (Element e : packaged) {
            IClass c = classes.get(e.getAttribute("xmi:id"));
            if (c == null) continue;
            for (Element a : children(e, "ownedAttribute")) {
                if (a.hasAttribute("association")) continue; // drawn as a relationship
                IAttribute attr = c.createAttribute();
                attr.setName(a.getAttribute("name"));
                attr.setVisibility(IAttribute.VISIBILITY_PRIVATE);
                String typeId = a.getAttribute("type");
                if (classes.containsKey(typeId)) attr.setType(classes.get(typeId));
                else attr.setType(byId.get(typeId).getAttribute("name"));
                attr.setMultiplicity(multiplicity(a));
                rows.merge(e.getAttribute("xmi:id"), 1, Integer::sum);
            }
        }

        DiagramManager diagrams = ApplicationManager.instance().getDiagramManager();
        IDiagramUIModel diagram = diagrams.createDiagram(IDiagramTypeConstants.DIAGRAM_TYPE_CLASS_DIAGRAM);
        diagram.setName(NAME);

        Map<String, IDiagramElement> shapes = new HashMap<>();
        int n = 0;
        for (Map.Entry<String, IClass> entry : classes.entrySet()) {
            IShapeUIModel shape = (IShapeUIModel) diagrams.createDiagramElement(diagram, entry.getValue());
            String className = entry.getValue().getName();
            // classes added to the XMI later get a row below the drawing
            int[] pos = POSITIONS.getOrDefault(className, new int[] {40 + (n % 6) * 300, 1420});
            shape.setBounds(pos[0], pos[1], className.equals("Spase") ? 340 : 260,
                    Math.max(70, 50 + 16 * rows.getOrDefault(entry.getKey(), 0)));
            shape.setRequestResetCaption(true);
            shapes.put(entry.getKey(), shape);
            n++;
        }

        for (Element e : packaged) {
            String id = e.getAttribute("xmi:id");
            for (Element g : children(e, "generalization")) {
                IGeneralization gen = factory.createGeneralization();
                gen.setFrom(classes.get(g.getAttribute("general")));
                gen.setTo(classes.get(id));
                diagrams.createConnector(diagram, gen, shapes.get(g.getAttribute("general")), shapes.get(id), null);
            }
            if (!e.getAttribute("xmi:type").equals("uml:Association")) continue;

            String[] ends = e.getAttribute("memberEnd").split(" ");
            Element part = byId.get(ends[0]);  // owned by the whole, typed by the target
            Element whole = byId.get(ends[1]); // typed by the owner
            IAssociation assoc = factory.createAssociation();
            assoc.setFrom(classes.get(whole.getAttribute("type")));
            assoc.setTo(classes.get(part.getAttribute("type")));

            IAssociationEnd from = (IAssociationEnd) assoc.getFromEnd();
            from.setMultiplicity(multiplicity(whole));
            from.setNavigable(IAssociationEnd.NAVIGABLE_UNSPECIFIED);
            if ("composite".equals(part.getAttribute("aggregation")))
                from.setAggregationKind(IAssociationEnd.AGGREGATION_KIND_COMPOSITED);

            IAssociationEnd to = (IAssociationEnd) assoc.getToEnd();
            to.setName(part.getAttribute("name"));
            to.setMultiplicity(multiplicity(part));
            to.setVisibility(IAssociationEnd.VISIBILITY_PRIVATE);
            to.setNavigable(IAssociationEnd.NAVIGABLE_NAVIGABLE);

            IConnectorUIModel line = (IConnectorUIModel) diagrams.createConnector(diagram, assoc,
                    shapes.get(whole.getAttribute("type")), shapes.get(part.getAttribute("type")),
                    route(part.getAttribute("name")));
            line.setRequestResetCaption(true);
        }

        diagrams.openDiagram(diagram);
    }

    /** The two FieldOfView points link the same boxes, so draw them side by side. */
    private static Point[] route(String role) {
        int x = role.equals("bottom_left") ? 1000 : role.equals("top_right") ? 1140 : 0;
        return x == 0 ? null : new Point[] {new Point(x, 830), new Point(x, 960)};
    }

    private static List<Element> children(Element parent, String tag) {
        List<Element> found = new ArrayList<>();
        for (Node n = parent.getFirstChild(); n != null; n = n.getNextSibling())
            if (n instanceof Element && ((Element) n).getTagName().equals(tag)) found.add((Element) n);
        return found;
    }

    private static String multiplicity(Element property) {
        String lower = children(property, "lowerValue").get(0).getAttribute("value");
        String upper = children(property, "upperValue").get(0).getAttribute("value");
        return lower.equals(upper) ? lower : lower + ".." + upper;
    }
}
