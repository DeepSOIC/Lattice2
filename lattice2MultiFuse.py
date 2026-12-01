#***************************************************************************
#*                                                                         *
#*   Copyright (c) 2025 - Victor Titov (DeepSOIC)                          *
#*                                               <vv.titov@gmail.com>      *
#*                                                                         *
#*   This program is free software; you can redistribute it and/or modify  *
#*   it under the terms of the GNU Lesser General Public License (LGPL)    *
#*   as published by the Free Software Foundation; either version 2 of     *
#*   the License, or (at your option) any later version.                   *
#*   for detail see the LICENCE text file.                                 *
#*                                                                         *
#*   This program is distributed in the hope that it will be useful,       *
#*   but WITHOUT ANY WARRANTY; without even the implied warranty of        *
#*   MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the         *
#*   GNU Library General Public License for more details.                  *
#*                                                                         *
#*   You should have received a copy of the GNU Library General Public     *
#*   License along with this program; if not, write to the Free Software   *
#*   Foundation, Inc., 59 Temple Place, Suite 330, Boston, MA  02111-1307  *
#*   USA                                                                   *
#*                                                                         *
#***************************************************************************

from lattice2Common import *
import FreeCAD as App
if App.GuiUp:
    import FreeCADGui as Gui

__title__="MultiFuse feature of Lattice2"
__author__ = "DeepSOIC+Claude.ai"

HELP_MESSAGE = \
"""Lattice2 MultiFuse feature. Fuses an array of (possibly) intersecting shapes, optionally onto a base shape.
To use, select Base (optional), then Tool, and invoke MultiFuse.

Lattice2 MultiFuse fuses each element of an array to the base shape, one by one. \
The main reason to use this instead of Part Union is if you have problematic \
intersections within the array, that will be eliminated if the fusion is done \
sequentially (for example, all these intersections are within Base solid). 

Lattice2 MultiFuse is likely somewhat slower than Part Union.

If Base is not set, the first element of Tool serves as the starting shape.

Only the top level compound of Tool is iterated over. \
Nested compounds are assumed to have no intersections within. \
If that is not the case, use 'Downgrade to Leaves' command to flatten the compound structure.\
"""

def makeMultiFuse(name):
    '''makeMultiFuse(name): makes a MultiFuse feature.'''
    obj = App.ActiveDocument.addObject("Part::FeaturePython",name)
    MultiFuse(obj)
    if App.GuiUp:
        ViewProviderMultiFuse(obj.ViewObject)
    return obj

class MultiFuse:
    "The MultiFuse object"
    def __init__(self,host):
        self.Type = "MultiFuse"
        host.addProperty('App::PropertyLink','Base',"MultiFuse","Optional starting shape to fuse Tool onto. If empty, the first element of Tool is used as the starting shape.")
        host.addProperty('App::PropertyLink','Tool',"MultiFuse","Compound of shapes to fuse, one by one; may intersect each other")
        host.addProperty('App::PropertyLength','Tolerance',"MultiFuse","Extra tolerance to use when searching for intersections, in addition to shape tolerance")
        host.addProperty('App::PropertyBool','Refine',"MultiFuse","If True, remove redundant edges and faces (splitter) after fusing everything")

        host.Proxy = self

    def execute(self,host):
        if host.Tool is None:
            raise ValueError(f"{host.Label}: Tool is not set")
        toolshape = host.Tool.Shape
        if toolshape.ShapeType == 'Compound':
            toolshapes = toolshape.childShapes()
        else:
            toolshapes = [toolshape]

        if host.Base is not None:
            baseshape = host.Base.Shape
            start = 0
        else:
            if len(toolshapes) == 0:
                raise ValueError(f"{host.Label}: Tool is an empty compound, and no Base is set")
            baseshape = toolshapes[0]
            start = 1

        for i in range(start, len(toolshapes)):
            try:
                baseshape = baseshape.fuse(toolshapes[i], host.Tolerance.Value)
            except Exception as err:
                App.Console.PrintError(f"{host.Label}: fuse failed on toolshape[{i}]\n")
                raise

        if host.Refine:
            baseshape = baseshape.removeSplitter()

        host.Shape = baseshape


class ViewProviderMultiFuse:
    "A View Provider for the MultiFuse feature"

    def __init__(self,vobj):
        vobj.Proxy = self

    def getIcon(self):
        return getIconPath("Lattice2_MultiFuse.svg")

    def attach(self, vobj):
        self.ViewObject = vobj
        self.Object = vobj.Object

    def __getstate__(self):
        return None

    def __setstate__(self,state):
        return None

    def dumps(self):
        return None

    def loads(self,state):
        return None

    def claimChildren(self):
        return [obj for obj in [self.Object.Base, self.Object.Tool] if obj is not None]

    def onDelete(self, feature, subelements): # subelements is a tuple of strings
        for obj in [self.Object.Base, self.Object.Tool]:
            if obj is None:
                continue
            try:
                obj.ViewObject.show()
            except Exception as err:
                App.Console.PrintError("Error in onDelete: " + str(err))
        return True

# -------------------------- /document object --------------------------------------------------

# -------------------------- Gui command --------------------------------------------------

def CreateMultiFuse(name):
    sel = Gui.Selection.getSelection()
    App.ActiveDocument.openTransaction("Create MultiFuse")
    Gui.addModule('lattice2MultiFuse')
    Gui.addModule('lattice2Executer')
    Gui.doCommand(f'f = lattice2MultiFuse.makeMultiFuse(name = {repr(name)})')
    if len(sel) == 2:
        Gui.doCommand('f.Base = Gui.Selection.getSelection()[0]')
        Gui.doCommand('f.Tool = Gui.Selection.getSelection()[1]')
    else:
        Gui.doCommand('f.Tool = Gui.Selection.getSelection()[0]')
    Gui.doCommand('lattice2Executer.executeFeature(f)')
    if len(sel) == 2:
        Gui.doCommand('f.Base.ViewObject.hide()')
    Gui.doCommand('f.Tool.ViewObject.hide()')
    Gui.doCommandGui('Gui.Selection.clearSelection()')
    Gui.doCommandGui('Gui.Selection.addSelection(f, "")')
    App.ActiveDocument.commitTransaction()

class CommandMultiFuse:
    "Command to create MultiFuse feature"
    def GetResources(self):
        return {'Pixmap'  : getIconPath("Lattice2_MultiFuse.svg"),
                'MenuText': "Multi fuse",
                'Accel': "",
                'ToolTip': "Fuse an array of (possibly intersecting) shapes one by one, optionally onto a base shape. Select Base (optional), then Tool, first."}

    def Activated(self):
        if len(Gui.Selection.getSelection()) in [1, 2] :
            CreateMultiFuse(name = "MultiFuse")
        else:
            infoMessage("Lattice2 MultiFuse", HELP_MESSAGE)

    def IsActive(self):
        if App.ActiveDocument is None:
            return False
        if activeBody() is not None:
            return False
        return len(Gui.Selection.getSelection()) in [0, 1, 2]

if App.GuiUp:
    Gui.addCommand('Lattice2_MultiFuse', CommandMultiFuse())

exportedCommands = ['Lattice2_MultiFuse']

# -------------------------- /Gui command --------------------------------------------------
